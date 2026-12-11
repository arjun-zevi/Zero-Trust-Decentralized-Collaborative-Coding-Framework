const mongoose = require("mongoose");
const Project = require("../models/Project");
const User = require("../models/User");
const Invitation = require("../models/Invitation");

async function createProject({ name, description, ownerId, collaborators = [] }) {
  return Project.create({ name, description, ownerId, collaborators });
}

async function listProjectsForUser({ userId, role }) {
  if (!mongoose.isValidObjectId(userId)) {
    const error = new Error("Invalid user id");
    error.statusCode = 400;
    throw error;
  }

  const filter =
    role === "owner"
      ? { ownerId: userId }
      : { $or: [{ ownerId: userId }, { collaborators: userId }] };

  return Project.find(filter)
    .populate("collaborators", "_id name email role")
    .sort({ createdAt: -1 });
}

async function addCollaboratorToProject({ projectId, ownerId, collaboratorId }) {
  if (!mongoose.isValidObjectId(ownerId)) {
    const error = new Error("Invalid owner id");
    error.statusCode = 400;
    throw error;
  }
  if (!mongoose.isValidObjectId(projectId)) {
    const error = new Error("Invalid projectId. Use a MongoDB ObjectId.");
    error.statusCode = 400;
    throw error;
  }
  if (!mongoose.isValidObjectId(collaboratorId)) {
    const error = new Error("Invalid collaboratorId. Use a MongoDB ObjectId.");
    error.statusCode = 400;
    throw error;
  }

  const [project, collaborator] = await Promise.all([
    Project.findOne({ _id: projectId, ownerId }),
    User.findOne({ _id: collaboratorId, role: "collaborator" })
  ]);

  if (!project) {
    const error = new Error("Project not found for this owner");
    error.statusCode = 404;
    throw error;
  }

  if (!collaborator) {
    const error = new Error("Collaborator not found");
    error.statusCode = 404;
    throw error;
  }

  const alreadyConnected = project.collaborators.some(
    (item) => item.toString() === collaboratorId.toString()
  );
  if (alreadyConnected) {
    const error = new Error("Collaborator is already connected to this project");
    error.statusCode = 409;
    throw error;
  }

  const existingInvitation = await Invitation.findOne({
    projectId,
    inviteeId: collaboratorId,
    status: "pending"
  });
  if (existingInvitation) {
    const error = new Error("An invitation is already pending for this collaborator");
    error.statusCode = 409;
    throw error;
  }

  return Invitation.create({ projectId, inviterId: ownerId, inviteeId: collaboratorId });
}

async function listInvitationsForUser(userId) {
  return Invitation.find({ inviteeId: userId, status: "pending" })
    .populate("projectId", "_id name description")
    .populate("inviterId", "_id name email")
    .sort({ createdAt: -1 });
}

async function respondToInvitation({ invitationId, userId, status }) {
  if (!mongoose.isValidObjectId(invitationId)) {
    const error = new Error("Invalid invitation id");
    error.statusCode = 400;
    throw error;
  }

  const invitation = await Invitation.findOne({ _id: invitationId, inviteeId: userId, status: "pending" });
  if (!invitation) {
    const error = new Error("Invitation not found or already responded to");
    error.statusCode = 404;
    throw error;
  }

  invitation.status = status;
  invitation.respondedAt = new Date();
  await invitation.save();

  if (status === "accepted") {
    await Project.findOneAndUpdate(
      { _id: invitation.projectId, $nor: [{ collaborators: invitation.inviteeId }] },
      { $addToSet: { collaborators: invitation.inviteeId } }
    );
  }

  return invitation.populate([
    { path: "projectId", select: "_id name description" },
    { path: "inviterId", select: "_id name email" }
  ]);
}

async function getProjectById(projectId) {
  if (!mongoose.isValidObjectId(projectId)) {
    const error = new Error("Invalid projectId. Use a MongoDB ObjectId.");
    error.statusCode = 400;
    throw error;
  }

  return Project.findById(projectId);
}

module.exports = {
  createProject,
  listProjectsForUser,
  addCollaboratorToProject,
  listInvitationsForUser,
  respondToInvitation,
  getProjectById
};
