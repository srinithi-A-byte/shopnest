const API = import.meta.env.VITE_API_URL || 'http://localhost:5000/api';
export function token(){return localStorage.getItem('access_token')}
export async function api(path, options={}){
 const headers={'Content-Type':'application/json',...(options.headers||{})}; if(token()) headers.Authorization=`Bearer ${token()}`;
 const res=await fetch(`${API}${path}`,{...options,headers}); const data=await res.json().catch(()=>({})); if(!res.ok) throw new Error(data.message||`Request failed (${res.status})`); return data;
}
