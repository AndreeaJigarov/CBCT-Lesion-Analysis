import axiom from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

const api = axiom.create({
  baseURL: API_BASE_URL,
  timeout: 100000,
});

export async function uploadFiles(files: File[]) {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));

  const res = await api.post('/upload', formData, {
    timeout: 60000
  })
  return res.data;
}

export { api }