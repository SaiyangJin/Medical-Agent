import { axiosInstance } from "../axios/axios.js";

export const listSessionsApi = () => axiosInstance.get("/api/sessions");

export const createSessionApi = (title = "新对话") =>
    axiosInstance.post("/api/sessions", { title });

export const getMessagesApi = (sessionId) =>
    axiosInstance.get(`/api/sessions/${sessionId}/messages`);

export const updateSessionApi = (sessionId, title) =>
    axiosInstance.put(`/api/sessions/${sessionId}`, { title });

export const deleteSessionApi = (sessionId) =>
    axiosInstance.delete(`/api/sessions/${sessionId}`);
