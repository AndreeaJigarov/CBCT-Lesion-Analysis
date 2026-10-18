import axiom, { AxiosError } from 'axios'
import type { ApiError, ApiErrorBody } from '../domain/type';

export const API_BASE_URL = "http://localhost:8000/api/v1";

const api = axiom.create({
  baseURL: API_BASE_URL,
  timeout: 100000,
});

export { api }

api.interceptors.response.use(
  (res) => res,
  (err: AxiosError<ApiErrorBody>) => {
    const apiError: ApiError = err.response?.data.error ?? {
      code: err.code === "ECONNABORTED" ? "TIMEOUT" : "NETWORK_ERROR",
      message: err.message
    }
    return Promise.reject(apiError)
  },
)

