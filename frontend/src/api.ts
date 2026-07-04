import axios from "axios";

export const api = axios.create({
  // 所有请求都会自动拼到这个后端地址后面。
  // 例如 getData("/api/v1/projects") 实际请求 http://localhost:8000/api/v1/projects。
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000",
});

api.interceptors.request.use((config) => {
  // Axios 拦截器：每个请求发出去之前都会先进到这里。
  // 我们用它统一加幂等号，避免每个按钮函数都重复写一遍。
  // 入门版暂时用 localStorage 里的用户 ID 模拟登录；后续接 JWT 后替换这里。
  config.headers["X-User-Id"] = localStorage.getItem("pm_user_id") ?? "1";
  const method = config.method?.toUpperCase();
  if (method && ["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    // 每次写操作生成一个幂等号，防止重复点击按钮导致重复提交。
    config.headers["X-Idempotent-Key"] = crypto.randomUUID();
  }
  return config;
});

export async function getData<T>(path: string): Promise<T> {
  // 后端统一返回 { code, message, data }。
  // 前端页面通常只关心 data，所以这里直接把 data 拆出来。
  const response = await api.get(path);
  return response.data.data as T;
}

export async function postData<T>(path: string, body: unknown): Promise<T> {
  const response = await api.post(path, body);
  return response.data.data as T;
}

export async function putData<T>(path: string, body: unknown): Promise<T> {
  const response = await api.put(path, body);
  return response.data.data as T;
}

export async function deleteData<T>(path: string): Promise<T> {
  const response = await api.delete(path);
  return response.data.data as T;
}
