import { axiosInstance } from "../axios/axios.js";

export const loginApi = (data) => axiosInstance.post("/api/auth/login", data);

export const registerApi = (data) => axiosInstance.post("/api/auth/register", data);

export const meApi = () => axiosInstance.get("/api/auth/me");
