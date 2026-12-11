const { approveCode } = require("../services/code.service");
const mongoose = require("mongoose");
const Approval = require("../models/Approval");
const Project = require("../models/Project");

async function approveController(req, res, next) {
  try {
    const { codeFileId, status, notes } = req.body;
    if (!codeFileId || !status) {
      return res.status(400).json({ message: "codeFileId and status are required" });
    }

    if (!["approved", "rejected"].includes(status)) {
      return res.status(400).json({ message: "status must be approved or rejected" });
    }

    const result = await approveCode({
      codeFileId,
      approverId: req.user.id,
      status,
      notes
    });

    return res.json({ message: "Approval decision recorded", ...result });
  } catch (error) {
    return next(error);
  }
}

async function getSubmissionHistoryController(req, res, next) {
  try {
    const { projectId } = req.query;
    if (!mongoose.isValidObjectId(projectId)) {
      return res.status(400).json({ message: "A valid projectId is required" });
    }

    const project = await Project.findOne({ _id: projectId, ownerId: req.user.id }).select("_id");
    if (!project) {
      return res.status(404).json({ message: "Project not found for this owner" });
    }

    const approvals = await Approval.find({ projectId, approverId: req.user.id })
      .populate("requestedBy", "name email")
      .populate("codeFileId", "filename language sourceCode anomalyResult submittedAt")
      .sort({ createdAt: -1 })
      .lean();

    return res.json({
      projectId,
      submissions: approvals.map((approval) => ({
        _id: approval._id,
        status: approval.status,
        notes: approval.notes,
        submittedAt: approval.codeFileId?.submittedAt || approval.createdAt,
        collaborator: approval.requestedBy
          ? { name: approval.requestedBy.name, email: approval.requestedBy.email }
          : null,
        codeFile: approval.codeFileId
          ? {
              _id: approval.codeFileId._id,
              filename: approval.codeFileId.filename,
              language: approval.codeFileId.language,
              sourceCode: approval.codeFileId.sourceCode,
              anomalyResult: approval.codeFileId.anomalyResult
            }
          : null
      }))
    });
  } catch (error) {
    return next(error);
  }
}

module.exports = { approveController, getSubmissionHistoryController };