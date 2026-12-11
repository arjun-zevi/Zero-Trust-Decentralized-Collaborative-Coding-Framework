const {
  createProject,
  listProjectsForUser,
  addCollaboratorToProject,
  listInvitationsForUser,
  respondToInvitation
} = require("../services/project.service");

async function createProjectController(req, res, next) {
  try {
    const { name, description, collaborators = [] } = req.body;
    if (!name) {
      return res.status(400).json({ message: "Project name is required" });
    }

    const project = await createProject({
      name,
      description,
      ownerId: req.user.id,
      collaborators
    });

    return res.status(201).json(project);
  } catch (error) {
    return next(error);
  }
}

async function listProjectsController(req, res, next) {
  try {
    const projects = await listProjectsForUser({
      userId: req.user.id,
      role: req.user.role
    });

    return res.json(projects);
  } catch (error) {
    return next(error);
  }
}

async function addCollaboratorController(req, res, next) {
  try {
    const { projectId } = req.params;
    const { collaboratorId } = req.body;

    if (!collaboratorId) {
      return res.status(400).json({ message: "collaboratorId is required" });
    }

    const invitation = await addCollaboratorToProject({
      projectId,
      ownerId: req.user.id,
      collaboratorId
    });

    return res.status(201).json(invitation);
  } catch (error) {
    return next(error);
  }
}

async function listInvitationsController(req, res, next) {
  try {
    return res.json(await listInvitationsForUser(req.user.id));
  } catch (error) {
    return next(error);
  }
}

async function respondToInvitationController(req, res, next) {
  try {
    const { status } = req.body;
    if (!["accepted", "rejected"].includes(status)) {
      return res.status(400).json({ message: "status must be accepted or rejected" });
    }
    return res.json(await respondToInvitation({
      invitationId: req.params.invitationId,
      userId: req.user.id,
      status
    }));
  } catch (error) {
    return next(error);
  }
}

module.exports = {
  createProjectController,
  listProjectsController,
  addCollaboratorController,
  listInvitationsController,
  respondToInvitationController
};
