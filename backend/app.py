import os
import json
from datetime import timedelta
from functools import wraps

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

# --------------------------------------------------
# APP CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "dev-only-change-me"
)

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///app.db"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["JWT_SECRET_KEY"] = os.getenv(
    "JWT_SECRET_KEY", "dev-jwt-change-me"
)

app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=8)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": os.getenv(
                "FRONTEND_ORIGIN",
                "http://localhost:5173"
            ).split(",")
        }
    }
)

db = SQLAlchemy(app)
jwt = JWTManager(app)


# --------------------------------------------------
# DATABASE MODELS
# --------------------------------------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(
        db.String(160), unique=True, nullable=False
    )
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), default="customer")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role
        }


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100))
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(500))

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description or "",
            "category": self.category or "",
            "price": self.price,
            "stock": self.stock,
            "image_url": self.image_url or ""
        }


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False
    )
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default="Placed")
    items_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime, server_default=db.func.now()
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "total": self.total,
            "status": self.status,
            "items": json.loads(self.items_json),
            "created_at": (
                self.created_at.isoformat()
                if self.created_at else ""
            )
        }


# --------------------------------------------------
# AUTHENTICATION HELPERS
# --------------------------------------------------

def get_current_user():
    identity = get_jwt_identity()

    if not identity:
        return None

    try:
        return db.session.get(User, int(identity))
    except (ValueError, TypeError):
        return None


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = get_current_user()

        if not user:
            return jsonify(message="User not found"), 404

        if user.role != "admin":
            return jsonify(message="Admin access required"), 403

        return fn(*args, **kwargs)

    return wrapper


# --------------------------------------------------
# ROOT ROUTE - FIXES ROOT URL NOT FOUND
# --------------------------------------------------

@app.get("/")
def home():
    return jsonify({
        "status": "success",
        "message": "SHOPNEST Backend is running!",
        "application": "SHOPNEST E-commerce Web Application",
        "health": "/api/health",
        "available_routes": [
            "/api/health",
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/me",
            "/api/products",
            "/api/orders",
            "/api/dashboard"
        ]
    }), 200


@app.get("/api")
def api_home():
    return jsonify({
        "status": "success",
        "message": "SHOPNEST API is working"
    }), 200


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "application": "SHOPNEST E-commerce Web Application"
    }), 200


# --------------------------------------------------
# AUTHENTICATION ROUTES
# --------------------------------------------------

@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or len(password) < 8:
        return jsonify({
            "message": "Name, email and password (8+ characters) are required"
        }), 400

    if User.query.filter_by(email=email).first():
        return jsonify({
            "message": "Email already registered"
        }), 409

    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role="customer"
    )

    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))

    return jsonify({
        "token": token,
        "user": user.to_dict()
    }), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(
        user.password_hash, password
    ):
        return jsonify({
            "message": "Invalid email or password"
        }), 401

    return jsonify({
        "token": create_access_token(identity=str(user.id)),
        "user": user.to_dict()
    }), 200


@app.get("/api/auth/me")
@jwt_required()
def me():
    user = get_current_user()

    if not user:
        return jsonify(message="User not found"), 404

    return jsonify(user=user.to_dict()), 200


# --------------------------------------------------
# PRODUCT ROUTES
# --------------------------------------------------

@app.get("/api/products")
def products():
    q = (request.args.get("q") or "").strip()

    query = Product.query

    if q:
        query = query.filter(
            db.or_(
                Product.name.ilike(f"%{q}%"),
                Product.category.ilike(f"%{q}%")
            )
        )

    result = query.order_by(Product.id.desc()).all()

    return jsonify({
        "products": [p.to_dict() for p in result]
    }), 200


@app.post("/api/products")
@admin_required
def add_product():
    data = request.get_json(silent=True) or {}

    try:
        price = float(data.get("price", 0))
        stock = int(data.get("stock", 0))
    except (ValueError, TypeError):
        return jsonify(
            message="Price and stock must be numbers"
        ), 400

    name = (data.get("name") or "").strip()

    if not name or price < 0 or stock < 0:
        return jsonify(
            message="Valid name, price and stock are required"
        ), 400

    product = Product(
        name=name,
        description=data.get("description", ""),
        category=data.get("category", ""),
        price=price,
        stock=stock,
        image_url=data.get("image_url", "")
    )

    db.session.add(product)
    db.session.commit()

    return jsonify(product=product.to_dict()), 201


@app.patch("/api/products/<int:pid>")
@admin_required
def edit_product(pid):
    product = db.session.get(Product, pid)

    if not product:
        return jsonify(message="Product not found"), 404

    data = request.get_json(silent=True) or {}

    for key in ["name", "description", "category", "image_url"]:
        if key in data:
            setattr(product, key, data[key])

    try:
        if "price" in data:
            product.price = float(data["price"])

        if "stock" in data:
            product.stock = int(data["stock"])

        if product.price < 0 or product.stock < 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify(
            message="Invalid price or stock"
        ), 400

    db.session.commit()

    return jsonify(product=product.to_dict()), 200


@app.delete("/api/products/<int:pid>")
@admin_required
def remove_product(pid):
    product = db.session.get(Product, pid)

    if not product:
        return jsonify(message="Product not found"), 404

    db.session.delete(product)
    db.session.commit()

    return jsonify(message="Product deleted"), 200


# --------------------------------------------------
# ORDER ROUTES
# --------------------------------------------------

@app.post("/api/orders")
@jwt_required()
def create_order():
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []

    if not isinstance(items, list) or not items:
        return jsonify(message="Cart is empty"), 400

    normalized = []
    total = 0

    try:
        for item in items:
            product_id = int(item.get("product_id", 0))
            quantity = int(item.get("quantity", 0))

            product = db.session.get(Product, product_id)

            if (
                not product
                or quantity < 1
                or product.stock < quantity
            ):
                return jsonify(
                    message="Product unavailable or insufficient stock"
                ), 400

            total += product.price * quantity

            normalized.append({
                "product_id": product.id,
                "name": product.name,
                "price": product.price,
                "quantity": quantity
            })

        # Reduce stock only after all items pass validation.
        for item in normalized:
            product = db.session.get(
                Product, item["product_id"]
            )
            product.stock -= item["quantity"]

        order = Order(
            user_id=int(get_jwt_identity()),
            total=round(total, 2),
            items_json=json.dumps(normalized)
        )

        db.session.add(order)
        db.session.commit()

        return jsonify(order=order.to_dict()), 201

    except Exception:
        db.session.rollback()
        app.logger.exception("Order creation failed")
        return jsonify(message="Unable to create order"), 500


@app.get("/api/orders")
@jwt_required()
def orders():
    user = get_current_user()

    if not user:
        return jsonify(message="User not found"), 404

    query = Order.query

    if user.role != "admin":
        query = query.filter_by(user_id=user.id)

    result = query.order_by(Order.id.desc()).all()

    return jsonify({
        "orders": [o.to_dict() for o in result]
    }), 200


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.get("/api/dashboard")
@admin_required
def dashboard():
    all_orders = Order.query.all()

    return jsonify({
        "products": Product.query.count(),
        "orders": len(all_orders),
        "revenue": round(
            sum(order.total for order in all_orders), 2
        )
    }), 200


# --------------------------------------------------
# ERROR HANDLERS
# --------------------------------------------------

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "status": "error",
        "message": "Route not found",
        "requested_path": request.path,
        "available_base": "/api"
    }), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        "status": "error",
        "message": "Method not allowed",
        "requested_path": request.path,
        "method": request.method
    }), 405


@app.errorhandler(500)
def server_error(error):
    db.session.rollback()

    return jsonify({
        "status": "error",
        "message": "Internal server error"
    }), 500


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

def initialize_database():
    with app.app_context():
        db.create_all()

        # Default demo administrator
        admin = User.query.filter_by(
            email="admin@example.com"
        ).first()

        if not admin:
            admin = User(
                name="Demo Admin",
                email="admin@example.com",
                password_hash=generate_password_hash(
                    "Admin123!"
                ),
                role="admin"
            )
            db.session.add(admin)

        # Sample products
        if Product.query.count() == 0:
            db.session.add_all([
                Product(
                    name="Everyday Backpack",
                    description="Durable everyday carry backpack.",
                    category="Accessories",
                    price=1499,
                    stock=12
                ),
                Product(
                    name="Wireless Headphones",
                    description="Comfortable wireless audio.",
                    category="Electronics",
                    price=2499,
                    stock=8
                ),
                Product(
                    name="Classic T-shirt",
                    description="Soft cotton regular-fit tee.",
                    category="Fashion",
                    price=599,
                    stock=20
                )
            ])

        db.session.commit()


initialize_database()


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("FLASK_DEBUG", "true").lower() == "true"
    )