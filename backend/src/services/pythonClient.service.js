const axios = require("axios");

const baseURL = process.env.PYTHON_AI_SERVICE_URL || "http://localhost:8000";

const client = axios.create({
  baseURL,
  timeout: 15000
});

async function abstractCode({ code, language }) {
  const { data } = await client.post("/api/ai/logic-abstract", { code, language });
  return data;
}

async function detectAnomaly({ code, language, normalSamples = [] }) {
  const { data } = await client.post("/api/ai/anomaly-detect", {
    code,
    language,
    normal_samples: normalSamples
  });
  return data;
}

async function reconstructCode({ code, language, mapping }) {
  const { data } = await client.post("/api/ai/logic-reconstruct", {
    code,
    language,
    mapping
  });
  return data;
}

module.exports = { abstractCode, detectAnomaly, reconstructCode };
