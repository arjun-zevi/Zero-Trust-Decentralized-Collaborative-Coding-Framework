const {
  uploadCode,
  getLatestCodeByProject,
  getLatestSubmittedCodeByProject,
  submitCode,
  createApproval
} = require("../services/code.service");
const CodeFile = require("../models/CodeFile");
const Project = require("../models/Project");

async function uploadCodeController(req, res, next) {
  try {
    const { projectId, code, filename, language, blockchainTxHash } = req.body;
    if (!projectId) {
      return res.status(400).json({ message: "projectId is required" });
    }

    const created = await uploadCode({
      file: req.file,
      code,
      filename,
      language,
      projectId,
      uploaderId: req.user.id,
      blockchainTxHash
    });

    return res.status(201).json(created);
  } catch (error) {
    return next(error);
  }
}

async function getAbstractedCodeController(req, res, next) {
  try {
    const { projectId } = req.query;
    if (!projectId) {
      return res.status(400).json({ message: "projectId query param is required" });
    }

    const codeFile = await getLatestCodeByProject(projectId);
    return res.json({
      projectId,
      codeFileId: codeFile._id,
      filename: codeFile.filename,
      language: codeFile.language,
      abstractedCode: codeFile.abstractedCode,
      mapping: codeFile.abstractionMapping || {}
    });
  } catch (error) {
    return next(error);
  }
}

async function recordBlockchainTransactionController(req, res, next) {
  try {
    const { codeFileId } = req.params;
    const { transactionHash } = req.body;
    if (!/^0x[a-fA-F0-9]{64}$/.test(transactionHash || "")) {
      return res.status(400).json({ message: "A valid transaction hash is required" });
    }
    const codeFile = await CodeFile.findById(codeFileId);
    if (!codeFile) return res.status(404).json({ message: "Code file not found" });
    const project = await Project.findById(codeFile.projectId);
    const allowed = project && (project.ownerId.toString() === req.user.id || codeFile.uploaderId.toString() === req.user.id || project.collaborators.some((id) => id.toString() === req.user.id));
    if (!allowed) return res.status(403).json({ message: "You are not a member of this project" });
    codeFile.blockchainTxHash = transactionHash;
    await codeFile.save();
    return res.json({ codeFileId: codeFile._id, transactionHash });
  } catch (error) {
    return next(error);
  }
}

async function submitCodeController(req, res, next) {
  try {
    const { codeFileId, approverId, notes, editedCode } = req.body;
    if (!codeFileId || !approverId) {
      return res.status(400).json({ message: "codeFileId and approverId are required" });
    }

    const { codeFile, anomalyResult } = await submitCode(codeFileId, editedCode);
    const approval = await createApproval({
      codeFileId,
      projectId: codeFile.projectId,
      requestedBy: req.user.id,
      approverId,
      notes
    });

    return res.json({ message: "Code submitted for approval", codeFile, approval, anomalyResult });
  } catch (error) {
    return next(error);
  }
}

async function getAnomalyResultController(req, res, next) {
  try {
    const { projectId } = req.query;
    if (!projectId) {
      return res.status(400).json({ message: "projectId query param is required" });
    }

    const codeFile = await getLatestCodeByProject(projectId);
    return res.json({
      projectId,
      codeFileId: codeFile._id,
      anomalyResult: codeFile.anomalyResult
    });
  } catch (error) {
    return next(error);
  }
}

async function getLatestSubmissionController(req, res, next) {
  try {
    const { projectId } = req.query;
    if (!projectId) {
      return res.status(400).json({ message: "projectId query param is required" });
    }

    const codeFile = await getLatestSubmittedCodeByProject(projectId);
    return res.json({
      projectId,
      codeFileId: codeFile._id,
      sourceCode: codeFile.sourceCode,
      abstractedCode: codeFile.abstractedCode,
      anomalyResult: codeFile.anomalyResult,
      submittedAt: codeFile.submittedAt,
      status: codeFile.status
    });
  } catch (error) {
    return next(error);
  }
}

module.exports = {
  uploadCodeController,
  getAbstractedCodeController,
  recordBlockchainTransactionController,
  submitCodeController,
  getAnomalyResultController,
  getLatestSubmissionController
};
