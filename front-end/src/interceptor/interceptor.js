import { ElMessage } from "element-plus";
import { axiosInstance } from "../axios/axios.js";

axiosInstance.interceptors.response.use(
    (response) => {
        const data = response.data;
        if (data.code !== 200) {
            ElMessage.error(data.msg || "请求失败");
            return Promise.reject(new Error(data.msg || "请求失败"));
        }
        return data.data;
    },
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem("token");
            ElMessage.error("登录已过期，请重新登录");
            window.location.reload();
        } else if (error.response) {
            ElMessage.error(error.response.data?.msg || "未捕获的系统错误");
        } else {
            ElMessage.error("网络异常，检查后端是否启动");
        }
        return Promise.reject(error);
    }
);
