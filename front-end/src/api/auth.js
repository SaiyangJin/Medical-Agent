import { axiosInstance } from "../axios/axios.js";

export const captchaApi = () => axiosInstance.get("/api/auth/captcha");

export const sendSmsApi = (data) =>
    axiosInstance.post("/api/auth/sms/send", data);

export const smsLoginApi = (data) =>
    axiosInstance.post("/api/auth/sms/login", data);

export const meApi = () => axiosInstance.get("/api/auth/me");
