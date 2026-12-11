import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000/api";

export const api = axios.create({
  baseURL: BASE_URL
});

export function setAuthToken(token) {
  if (token) {
    api.defaults.headers.common.Authorization = `Bearer ${token}`;
  } else {
    delete api.defaults.headers.common.Authorization;
  }
}

export async function login(payload) {
  const { data } = await api.post("/auth/login", payload);
  return data;
}

export async function register(payload) {
  const { data } = await api.post("/auth/register", payload);
  return data;
}

export async function getProjects() {
  const { data } = await api.get("/projects");
  return data;
}

export async function getInvitations() {
  const { data } = await api.get("/invitations");
  return data;
}

export async function respondToInvitation(invitationId, status) {
  const { data } = await api.patch(`/invitations/${invitationId}`, { status });
  return data;
}

export async function createProject(payload) {
  const { data } = await api.post("/projects", payload);
  return data;
}

export async function addCollaboratorToProject(projectId, collaboratorId) {
  const { data } = await api.post(`/projects/${projectId}/collaborators`, { collaboratorId });
  return data;
}

export async function getCollaborators() {
  const { data } = await api.get("/auth/collaborators");
  return data;
}

export async function uploadCode(payload) {
  const isFormData = payload instanceof FormData;
  const { data } = await api.post("/upload-code", payload, {
    headers: isFormData ? { "Content-Type": "multipart/form-data" } : undefined
  });
  return data;
}

export async function getAbstractedCode(projectId) {
  const { data } = await api.get("/abstracted-code", { params: { projectId } });
  return data;
}

export async function recordBlockchainTransaction(codeFileId, transactionHash) {
  const { data } = await api.patch(`/code-files/${codeFileId}/blockchain`, { transactionHash });
  return data;
}

export async function recordAuditVersion(payload) {
  const { data } = await api.post("/audit/record", payload);
  return data;
}

export async function submitCode(payload) {
  const { data } = await api.post("/submit-code", payload);
  return data;
}

export async function getAnomalyResult(projectId) {
  const { data } = await api.get("/anomaly-result", { params: { projectId } });
  return data;
}

export async function getLatestSubmission(projectId) {
  const { data } = await api.get("/latest-submission", { params: { projectId } });
  return data;
}

export async function approveChange(payload) {
  const { data } = await api.post("/approve", payload);
  return data;
}

export async function getSubmissionHistory(projectId) {
  const { data } = await api.get("/submission-history", { params: { projectId } });
  return data;
}
