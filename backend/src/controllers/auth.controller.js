const { registerUser, loginUser, listCollaboratorUsers } = require("../services/auth.service");

async function register(req, res, next) {
  try {
    const { name, email, password, role } = req.body;
    if (!name || !email || !password || !role) {
      return res.status(400).json({ message: "name, email, password, role are required" });
    }

    const { user, token } = await registerUser({ name, email, password, role });
    return res.status(201).json({
      token,
      user: { id: user._id, name: user.name, email: user.email, role: user.role }
    });
  } catch (error) {
    return next(error);
  }
}

async function login(req, res, next) {
  try {
    const { email, password } = req.body;
    if (!email || !password) {
      return res.status(400).json({ message: "email and password are required" });
    }

    const { user, token } = await loginUser({ email, password });
    return res.json({
      token,
      user: { id: user._id, name: user.name, email: user.email, role: user.role }
    });
  } catch (error) {
    return next(error);
  }
}

async function listCollaborators(req, res, next) {
  try {
    const users = await listCollaboratorUsers();
    return res.json(users);
  } catch (error) {
    return next(error);
  }
}

module.exports = { register, login, listCollaborators };
