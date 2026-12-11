const fs = require("fs/promises");
const path = require("path");
const mongoose = require("mongoose");
const CodeFile = require("../models/CodeFile");
const Approval = require("../models/Approval");
const Project = require("../models/Project");
const { getProjectById } = require("./project.service");
const { abstractCode, detectAnomaly, reconstructCode } = require("./pythonClient.service");
const crypto = require("crypto");

function hashCode(sourceCode) {
  return crypto.createHash("sha256").update(sourceCode, "utf8").digest("hex");
}

function assertObjectId(value, fieldName) {
  if (!mongoose.isValidObjectId(value)) {
    const error = new Error(`Invalid ${fieldName}. Use a MongoDB ObjectId.`);
    error.statusCode = 400;
    throw error;
  }
}

async function readSourceCode(file, rawCode) {
  if (rawCode && rawCode.trim()) {
    return rawCode;
  }
  if (!file) {
    const error = new Error("Provide code text or upload a source file");
    error.statusCode = 400;
    throw error;
  }

  const absolutePath = path.resolve(file.path);
  return fs.readFile(absolutePath, "utf-8");
}

async function uploadCode({ file, code, filename, language, projectId, uploaderId, blockchainTxHash = "" }) {
  const project = await getProjectById(projectId);
  if (!project) {
    const error = new Error("Project not found");
    error.statusCode = 404;
    throw error;
  }

  const sourceCode = await readSourceCode(file, code);
  const normalizedLanguage = (language || "python").toLowerCase();
  const abstractionResponse = await abstractCode({
    code: sourceCode,
    language: normalizedLanguage
  });
  return CodeFile.create({
    projectId,
    uploaderId,
    filename: filename || file?.originalname || "snippet.txt",
    language: normalizedLanguage,
    sourceCode,
    codeHash: hashCode(sourceCode),
    blockchainTxHash,
    abstractedCode: abstractionResponse.abstracted_code || "",
    abstractionMapping: abstractionResponse.mapping || {},
    anomalyResult: {
      label: "normal",
      anomalyScore: 0,
      isSuspicious: false,
      features: {}
    }
  });
}

async function getLatestCodeByProject(projectId) {
  assertObjectId(projectId, "projectId");

  const codeFile = await CodeFile.findOne({ projectId }).sort({ createdAt: -1 });
  if (!codeFile) {
    const error = new Error("No uploaded code for this project");
    error.statusCode = 404;
    throw error;
  }

  return codeFile;
}

async function getLatestSubmittedCodeByProject(projectId) {
  assertObjectId(projectId, "projectId");

  const codeFile = await CodeFile.findOne({ projectId, status: "submitted" }).sort({
    submittedAt: -1,
    updatedAt: -1
  });
  if (!codeFile) {
    const error = new Error("No submitted code found for this project");
    error.statusCode = 404;
    throw error;
  }

  return codeFile;
}

async function submitCode(codeFileId, editedCode) {
  assertObjectId(codeFileId, "codeFileId");

  const codeFile = await CodeFile.findById(codeFileId);
  if (!codeFile) {
    const error = new Error("Code file not found");
    error.statusCode = 404;
    throw error;
  }

  if (editedCode && editedCode.trim()) {
    // Collaborator submits abstracted code; reconstruct original using the latest mapping.
    const latestMappedVersion = await CodeFile.findOne({
      projectId: codeFile.projectId,
      _id: { $ne: codeFile._id },
      abstractionMapping: { $exists: true, $ne: {} }
    }).sort({ updatedAt: -1, createdAt: -1 });

    let reconstructedSource = editedCode;
    if (latestMappedVersion?.abstractionMapping) {
      try {
        const reconstructed = await reconstructCode({
          code: editedCode,
          language: codeFile.language,
          mapping: latestMappedVersion.abstractionMapping
        });
        reconstructedSource = reconstructed.reconstructed_code || editedCode;
      } catch (_reconstructError) {
        reconstructedSource = editedCode;
      }
    }

    codeFile.abstractedCode = editedCode;
    codeFile.sourceCode = reconstructedSource;
    if (latestMappedVersion?.abstractionMapping) {
      codeFile.abstractionMapping = latestMappedVersion.abstractionMapping;
    }
  }

  const previousVersions = await CodeFile.find({
    projectId: codeFile.projectId,
    _id: { $ne: codeFile._id }
  })
    .sort({ createdAt: -1 })
    .limit(5);

  const normalSamples = previousVersions.map((item) => item.sourceCode).filter(Boolean);
  const baselineSamples = normalSamples.length ? [...normalSamples] : [codeFile.sourceCode];
  while (baselineSamples.length < 5) {
    baselineSamples.push(baselineSamples[baselineSamples.length - 1] || codeFile.sourceCode);
  }
  const anomalyResponse = await detectAnomaly({
    code: codeFile.sourceCode,
    language: codeFile.language,
    normalSamples: baselineSamples.slice(0, 5)
  });

  codeFile.codeHash = hashCode(codeFile.sourceCode);
  codeFile.status = "submitted";
  codeFile.submittedAt = new Date();
  codeFile.anomalyResult = {
    label: anomalyResponse.label,
    anomalyScore: anomalyResponse.anomaly_score,
    isSuspicious: anomalyResponse.is_suspicious,
    features: anomalyResponse.features || {},
    reasons: anomalyResponse.reasons?.length
      ? anomalyResponse.reasons
      : (anomalyResponse.is_suspicious ? ["Pattern differs from baseline"] : ["Within normal bounds"])
  };
  await codeFile.save();

  return { codeFile, anomalyResult: codeFile.anomalyResult };
}

async function createApproval({ codeFileId, projectId, requestedBy, approverId, notes }) {
  assertObjectId(codeFileId, "codeFileId");
  assertObjectId(projectId, "projectId");
  assertObjectId(requestedBy, "requestedBy");
  assertObjectId(approverId, "approverId");

  return Approval.create({
    codeFileId,
    projectId,
    requestedBy,
    approverId,
    notes,
    status: "pending"
  });
}

async function approveCode({ codeFileId, approverId, status, notes }) {
  assertObjectId(codeFileId, "codeFileId");
  assertObjectId(approverId, "approverId");

  const codeFile = await CodeFile.findById(codeFileId);
  if (!codeFile) {
    const error = new Error("Code file not found");
    error.statusCode = 404;
    throw error;
  }

  const approval = await Approval.findOne({ codeFileId, approverId, status: "pending" }).sort({ createdAt: -1 });
  if (!approval) {
    const error = new Error("No pending approval request found for this approver");
    error.statusCode = 404;
    throw error;
  }

  approval.status = status;
  approval.notes = notes || approval.notes;
  await approval.save();

  codeFile.status = status === "approved" ? "approved" : "rejected";
  await codeFile.save();

  if (status === "approved") {
    return { approval, codeFile, activeCode: codeFile };
  }

  const project = await Project.findById(codeFile.projectId);
  const latestApprovedCode = await CodeFile.findOne({
    projectId: codeFile.projectId,
    _id: { $ne: codeFile._id },
    status: "approved"
  }).sort({ updatedAt: -1, createdAt: -1 });

  const latestOwnerUploadedCode = project
    ? await CodeFile.findOne({
        projectId: codeFile.projectId,
        _id: { $ne: codeFile._id },
        status: "uploaded",
        uploaderId: project.ownerId
      }).sort({ updatedAt: -1, createdAt: -1 })
    : null;

  const fallbackCode = latestApprovedCode || latestOwnerUploadedCode;

  return { approval, codeFile, activeCode: fallbackCode || null };
}

module.exports = {
  uploadCode,
  getLatestCodeByProject,
  getLatestSubmittedCodeByProject,
  submitCode,
  createApproval,
  approveCode
};
