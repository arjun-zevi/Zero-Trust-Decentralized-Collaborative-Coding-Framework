import { useEffect, useRef, useState } from "react";
import CodeEditor from "./CodeEditor";
import {
  addCollaboratorToProject,
  approveChange,
  createProject,
  getAbstractedCode,
  getCollaborators,
  getLatestSubmission,
  getProjects,
  uploadCode
} from "../services/api";
import { anchorCodeVersion, auditEnabled, hashSourceCode } from "../services/sepoliaAudit";

export default function OwnerWorkspace() {
  const [projectId, setProjectId] = useState("");
  const [projects, setProjects] = useState([]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [collaborators, setCollaborators] = useState([]);
  const [selectedCollaboratorId, setSelectedCollaboratorId] = useState("");
  const [projectName, setProjectName] = useState("");
  const [showProjectModal, setShowProjectModal] = useState(false);
  const [language, setLanguage] = useState("python");
  const [editorValue, setEditorValue] = useState("# Write or upload code here\n");
  const [selectedFile, setSelectedFile] = useState(null);
  const [abstractedCode, setAbstractedCode] = useState("");
  const [latestSubmission, setLatestSubmission] = useState(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [reviewLoading, setReviewLoading] = useState(false);
  const lastSubmissionRef = useRef("");

  useEffect(() => {
    let ignore = false;

    async function loadInitialData() {
      setProjectsLoading(true);
      try {
        const [projectResponse, collaboratorResponse] = await Promise.all([
          getProjects(),
          getCollaborators()
        ]);

        if (ignore) {
          return;
        }

        setProjects(projectResponse);
        setCollaborators(collaboratorResponse);
        if (projectResponse[0]?._id) {
          setProjectId((current) => current || projectResponse[0]._id);
        }
      } catch (loadError) {
        if (!ignore) {
          setError(loadError?.response?.data?.message || loadError.message || "Unable to load workspace");
        }
      } finally {
        if (!ignore) {
          setProjectsLoading(false);
        }
      }
    }

    loadInitialData();
    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    if (!projectId) {
      setLatestSubmission(null);
      lastSubmissionRef.current = "";
      return;
    }

    let ignore = false;
    let timerId;

    async function pollSubmission() {
      try {
        const submission = await getLatestSubmission(projectId);
        if (ignore) {
          return;
        }

        const marker = `${submission.codeFileId}:${submission.submittedAt || ""}`;
        if (marker !== lastSubmissionRef.current) {
          lastSubmissionRef.current = marker;
          setLatestSubmission(submission);
          setEditorValue(submission.sourceCode || "");
          setAbstractedCode(submission.abstractedCode || "");
          setStatus("New collaborator submission received automatically");
        }
      } catch (pollError) {
        if (pollError?.response?.status === 404) {
          if (!ignore) {
            setLatestSubmission(null);
          }
          return;
        }

        if (!ignore) {
          setError(pollError?.response?.data?.message || pollError.message || "Unable to load latest submission");
        }
      }
    }

    pollSubmission();
    timerId = setInterval(pollSubmission, 4000);

    return () => {
      ignore = true;
      clearInterval(timerId);
    };
  }, [projectId]);

  async function runAction(action) {
    setLoading(true);
    setError("");
    setStatus("");

    try {
      await action();
    } catch (actionError) {
      setError(actionError?.response?.data?.message || actionError.message || "Action failed");
    } finally {
      setLoading(false);
    }
  }

  function ensureProject() {
    if (!projectId) {
      throw new Error("Select a project first");
    }
  }

  function replaceProject(updatedProject) {
    setProjects((current) =>
      current.map((project) => (project._id === updatedProject._id ? updatedProject : project))
    );
  }

  const selectedProject = projects.find((project) => project._id === projectId);

  function handleCreateProject() {
    return runAction(async () => {
      if (!projectName.trim()) {
        throw new Error("Project name is required");
      }

      const created = await createProject({ name: projectName.trim() });
      setProjects((current) => [created, ...current]);
      setProjectId(created._id);
      setProjectName("");
      setShowProjectModal(false);
      setStatus("Project created");
    });
  }

  function handleAddCollaborator() {
    return runAction(async () => {
      ensureProject();
      if (!selectedCollaboratorId) {
        throw new Error("Select a collaborator");
      }

      await addCollaboratorToProject(projectId, selectedCollaboratorId);
      setSelectedCollaboratorId("");
      setStatus("Invitation sent. The collaborator must accept it before joining the project.");
    });
  }

  function handleUpload() {
    return runAction(async () => {
      ensureProject();

      const sourceForUpload = selectedFile ? await selectedFile.text() : editorValue;
      let blockchainTxHash = "";
      if (auditEnabled()) {
        const codeHash = await hashSourceCode(sourceForUpload);
        const chain = await anchorCodeVersion({ projectId, codeHash });
        blockchainTxHash = chain.transactionHash;
      }

      let response;
      if (selectedFile) {
        const formData = new FormData();
        formData.append("projectId", projectId);
        formData.append("language", language);
        formData.append("filename", selectedFile.name);
        formData.append("blockchainTxHash", blockchainTxHash);
        formData.append("sourceCodeFile", selectedFile);
        response = await uploadCode(formData);
      } else {
        response = await uploadCode({
          projectId,
          language,
          filename: "owner_code.py",
          code: editorValue,
          blockchainTxHash
        });
      }

      setEditorValue(response.sourceCode || editorValue);
      setAbstractedCode(response.abstractedCode || "");
      setStatus("Owner code uploaded successfully");
    });
  }

  function handleLoadAbstractedCode() {
    return runAction(async () => {
      ensureProject();
      const response = await getAbstractedCode(projectId);
      setAbstractedCode(response.abstractedCode || "");
      setStatus("Abstracted code loaded");
    });
  }

  async function handleDecision(nextStatus) {
    if (!latestSubmission?.codeFileId) {
      setError("No collaborator submission available for review");
      return;
    }

    setReviewLoading(true);
    setError("");
    setStatus("");

    try {
      const response = await approveChange({
        codeFileId: latestSubmission.codeFileId,
        status: nextStatus,
        notes: nextStatus === "approved" ? "Owner accepted submission" : "Owner rejected submission"
      });

      if (nextStatus === "approved") {
        setStatus("Submission accepted. Current code remains active.");
        setLatestSubmission(null);
      } else {
        if (response?.activeCode?.sourceCode) {
          setEditorValue(response.activeCode.sourceCode);
        }
        if (response?.activeCode?.abstractedCode) {
          setAbstractedCode(response.activeCode.abstractedCode);
        }
        setStatus("Submission rejected. Reverted to previous code.");
        setLatestSubmission(null);
      }
    } catch (reviewError) {
      setError(reviewError?.response?.data?.message || reviewError.message || "Unable to submit decision");
    } finally {
      setReviewLoading(false);
    }
  }

  return (
    <section className="workspace-grid owner-grid">
      <div className="panel">
        <h2>Project Control</h2>

        <div className="button-row">
          <button type="button" onClick={() => setShowProjectModal(true)} disabled={loading}>
            Create Project
          </button>
        </div>

        <label>
          Select Project
          <select
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
            disabled={projectsLoading || loading}
          >
            <option value="">{projectsLoading ? "Loading projects..." : "Select a project"}</option>
            {projects.map((project) => (
              <option key={project._id} value={project._id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>

        {!projectsLoading && !projects.length ? (
          <p className="status error">No projects yet. Create one to start.</p>
        ) : null}

        <label>
          Add Collaborator
          <select
            value={selectedCollaboratorId}
            onChange={(event) => setSelectedCollaboratorId(event.target.value)}
            disabled={loading}
          >
            <option value="">Select collaborator</option>
            {collaborators.map((collaborator) => (
              <option key={collaborator._id} value={collaborator._id}>
                {collaborator.name} ({collaborator.email})
              </option>
            ))}
          </select>
        </label>

        <button type="button" onClick={handleAddCollaborator} disabled={loading || !projectId}>
          Connect Collaborator
        </button>

        {selectedProject?.collaborators?.length ? (
          <div className="people-list">
            {selectedProject.collaborators.map((collaborator) => (
              <span key={collaborator._id} className="person-pill">
                {collaborator.name}
              </span>
            ))}
          </div>
        ) : (
          <p className="helper-text">No collaborators connected to this project yet.</p>
        )}

        <label>
          Language
          <select value={language} onChange={(event) => setLanguage(event.target.value)}>
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
            <option value="java">Java</option>
          </select>
        </label>

        <label>
          Select File
          <input type="file" onChange={(event) => setSelectedFile(event.target.files?.[0] || null)} />
        </label>

        <div className="button-row">
          <button type="button" onClick={handleUpload} disabled={loading || !projectId}>
            Upload Code
          </button>
          <button type="button" onClick={handleLoadAbstractedCode} disabled={loading || !projectId}>
            Show Abstracted Code
          </button>
        </div>

        {status ? <p className="status ok">{status}</p> : null}
        {error ? <p className="status error">{error}</p> : null}
      </div>

      <div className="panel">
        <h2>Live Collaborator Submission</h2>
        {latestSubmission ? (
          <>
            <p>
              Status: <strong>{latestSubmission.status}</strong>
            </p>
            <p>
              Anomaly Score: <strong>{latestSubmission.anomalyResult?.anomalyScore ?? 0}</strong>
            </p>
            <p>
              Label: <strong>{latestSubmission.anomalyResult?.label || "normal"}</strong>
            </p>
            <div className="button-row">
              <button type="button" onClick={() => handleDecision("approved")} disabled={reviewLoading}>
                Accept
              </button>
              <button type="button" onClick={() => handleDecision("rejected")} disabled={reviewLoading}>
                Reject
              </button>
            </div>
          </>
        ) : (
          <p className="helper-text">Waiting for collaborator submission. This panel auto-refreshes every 4 seconds.</p>
        )}
      </div>

      <div className="panel panel-full">
        <h2>Owner Editor</h2>
        <CodeEditor language={language} value={editorValue} onChange={setEditorValue} />
      </div>

      <div className="panel panel-full">
        <h2>Abstracted Code</h2>
        <pre className="output">{abstractedCode || "Upload owner code to generate abstracted code."}</pre>
      </div>

      {showProjectModal ? (
        <div className="modal-backdrop" onClick={() => setShowProjectModal(false)}>
          <div className="modal-card" onClick={(event) => event.stopPropagation()}>
            <h3>Create Project</h3>
            <label>
              Project Name
              <input
                value={projectName}
                onChange={(event) => setProjectName(event.target.value)}
                placeholder="Enter project name"
                autoFocus
              />
            </label>
            <div className="button-row modal-actions">
              <button type="button" onClick={handleCreateProject} disabled={loading}>
                Create
              </button>
              <button
                type="button"
                className="button-secondary"
                onClick={() => {
                  setShowProjectModal(false);
                  setProjectName("");
                }}
                disabled={loading}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
