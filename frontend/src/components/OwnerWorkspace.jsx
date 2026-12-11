import { useEffect, useState } from "react";
import CodeEditor from "./CodeEditor";
import {
  addCollaboratorToProject,
  approveChange,
  createProject,
  getCollaborators,
  getProjects,
  getSubmissionHistory,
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
  const [submissionHistory, setSubmissionHistory] = useState([]);
  const [showSubmissionHistory, setShowSubmissionHistory] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [blockchainTxHash, setBlockchainTxHash] = useState("");
  const [loading, setLoading] = useState(false);
  const [reviewLoadingId, setReviewLoadingId] = useState("");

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
      setSubmissionHistory([]);
      return;
    }

    let ignore = false;
    let timerId;

    async function pollSubmissionHistory() {
      try {
        const response = await getSubmissionHistory(projectId);
        if (ignore) {
          return;
        }
        setSubmissionHistory(response.submissions || []);
      } catch (pollError) {
        if (!ignore) {
          setError(pollError?.response?.data?.message || pollError.message || "Unable to load submissions");
        }
      }
    }

    pollSubmissionHistory();
    timerId = setInterval(pollSubmissionHistory, 4000);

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
  const pendingSubmissions = submissionHistory.filter(
    (submission) => submission.status === "pending" && submission.codeFile
  );

  async function loadSubmissionHistory() {
    if (!projectId) {
      setError("Select a project first");
      return;
    }

    setHistoryLoading(true);
    setError("");
    try {
      const response = await getSubmissionHistory(projectId);
      setSubmissionHistory(response.submissions || []);
    } catch (historyError) {
      setError(historyError?.response?.data?.message || historyError.message || "Unable to load submission history");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function handleToggleSubmissionHistory() {
    if (showSubmissionHistory) {
      setShowSubmissionHistory(false);
      return;
    }

    setShowSubmissionHistory(true);
    await loadSubmissionHistory();
  }

  function handleCreateProject() {
    return runAction(async () => {
      if (!projectName.trim()) {
        throw new Error("Project name is required");
      }

      const created = await createProject({ name: projectName.trim() });
      setProjects((current) => [created, ...current]);
      setProjectId(created._id);
      setSubmissionHistory([]);
      setShowSubmissionHistory(false);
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
      setBlockchainTxHash(blockchainTxHash);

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

  async function handleDecision(submission, nextStatus) {
    const codeFileId = submission.codeFile?._id;
    if (!codeFileId) {
      setError("This submission no longer has an associated code file");
      return;
    }

    setReviewLoadingId(codeFileId);
    setError("");
    setStatus("");

    try {
      const response = await approveChange({
        codeFileId,
        status: nextStatus,
        notes: nextStatus === "approved" ? "Owner accepted submission" : "Owner rejected submission"
      });

      if (nextStatus === "approved") {
        if (response?.activeCode?.sourceCode) {
          setEditorValue(response.activeCode.sourceCode);
        }
        if (response?.activeCode?.abstractedCode) {
          setAbstractedCode(response.activeCode.abstractedCode);
        }
        setStatus("Submission accepted. Current code remains active.");
      } else {
        if (response?.activeCode?.sourceCode) {
          setEditorValue(response.activeCode.sourceCode);
        }
        if (response?.activeCode?.abstractedCode) {
          setAbstractedCode(response.activeCode.abstractedCode);
        }
        setStatus("Submission rejected. Reverted to previous code.");
      }
      await loadSubmissionHistory();
    } catch (reviewError) {
      setError(reviewError?.response?.data?.message || reviewError.message || "Unable to submit decision");
    } finally {
      setReviewLoadingId("");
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
            onChange={(event) => {
              setProjectId(event.target.value);
              setSubmissionHistory([]);
              setShowSubmissionHistory(false);
            }}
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

        {blockchainTxHash ? (
          <p className="status ok">
            Blockchain confirmed.{" "}
            <a
              href={`https://sepolia.etherscan.io/tx/${blockchainTxHash}`}
              target="_blank"
              rel="noreferrer"
            >
              View transaction on Etherscan
            </a>
          </p>
        ) : null}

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

        {status ? <p className="status ok">{status}</p> : null}
        {error ? <p className="status error">{error}</p> : null}
      </div>

      <div className="workspace-main">
        <div className="workspace-toolbar">
          <button type="button" onClick={handleUpload} disabled={loading || !projectId}>
            Upload Code
          </button>
          <button
            type="button"
            className="button-secondary"
            onClick={handleToggleSubmissionHistory}
            disabled={!projectId || historyLoading}
          >
            {showSubmissionHistory ? "Hide Submission History" : "Submission History"}
          </button>
        </div>

      <div className="panel">
        <div className="submission-history-heading">
          <h2>Submissions To Review</h2>
          <span className="helper-text">{pendingSubmissions.length} pending</span>
        </div>
        {pendingSubmissions.length ? (
          pendingSubmissions.map((submission) => {
            const anomaly = submission.codeFile?.anomalyResult || {};
            const isReviewing = reviewLoadingId === submission.codeFile?._id;
            return (
              <article className="submission-history-item" key={submission._id}>
                <div className="submission-history-heading">
                  <strong>{submission.collaborator?.name || "Unknown collaborator"}</strong>
                  <strong className="submission-status submission-status-pending">Pending</strong>
                </div>
                <p className="helper-text">
                  {submission.collaborator?.email ? `${submission.collaborator.email} · ` : ""}
                  {submission.codeFile?.filename || "Code submission"}
                  {submission.codeFile?.language ? ` · ${submission.codeFile.language}` : ""}
                </p>
                <p>
                  Anomaly score: <strong>{Number(anomaly.anomalyScore ?? 0).toFixed(2)}</strong>
                  {" · "}
                  Label: <strong>{anomaly.label || "unknown"}</strong>
                </p>
                {anomaly.reasons?.length ? (
                  <p className="helper-text">{anomaly.reasons.join("; ")}</p>
                ) : null}
                <div className="button-row">
                  <button
                    type="button"
                    onClick={() => handleDecision(submission, "approved")}
                    disabled={Boolean(reviewLoadingId)}
                  >
                    {isReviewing ? "Saving..." : "Accept"}
                  </button>
                  <button
                    type="button"
                    className="button-secondary"
                    onClick={() => handleDecision(submission, "rejected")}
                    disabled={Boolean(reviewLoadingId)}
                  >
                    Reject
                  </button>
                </div>
                {submission.codeFile?.sourceCode ? (
                  <details>
                    <summary>View submitted code</summary>
                    <pre className="output submission-code">{submission.codeFile.sourceCode}</pre>
                  </details>
                ) : null}
              </article>
            );
          })
        ) : (
          <p className="helper-text">No submissions are waiting for review. New submissions appear automatically.</p>
        )}
      </div>

      {showSubmissionHistory ? (
        <div className="panel panel-full">
          <div className="submission-history-heading">
            <h2>Collaborator Submissions</h2>
            <button
              type="button"
              className="button-secondary"
              onClick={loadSubmissionHistory}
              disabled={historyLoading}
            >
              {historyLoading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
          {historyLoading ? <p className="helper-text">Loading submissions...</p> : null}
          {!historyLoading && submissionHistory.length === 0 ? (
            <p className="helper-text">No collaborator submissions found for this project.</p>
          ) : null}
          {submissionHistory.map((submission) => (
            <article className="submission-history-item" key={submission._id}>
              <div className="submission-history-heading">
                <div>
                  <strong>{submission.collaborator?.name || "Unknown collaborator"}</strong>
                  {submission.collaborator?.email ? (
                    <span className="helper-text"> · {submission.collaborator.email}</span>
                  ) : null}
                </div>
                <strong className={`submission-status submission-status-${submission.status}`}>
                  {submission.status}
                </strong>
              </div>
              <p className="helper-text">
                {submission.codeFile?.filename || "Code submission"}
                {submission.codeFile?.language ? ` · ${submission.codeFile.language}` : ""}
                {submission.submittedAt ? ` · ${new Date(submission.submittedAt).toLocaleString()}` : ""}
              </p>
              {submission.notes ? <p className="helper-text">Review note: {submission.notes}</p> : null}
              <p className="helper-text">
                Anomaly: {submission.codeFile?.anomalyResult?.label || "unknown"}
                {submission.codeFile?.anomalyResult?.anomalyScore != null
                  ? ` (${Number(submission.codeFile.anomalyResult.anomalyScore).toFixed(2)})`
                  : ""}
              </p>
              {submission.codeFile?.sourceCode ? (
                <details>
                  <summary>View submitted code</summary>
                  <pre className="output submission-code">{submission.codeFile.sourceCode}</pre>
                </details>
              ) : null}
            </article>
          ))}
        </div>
      ) : null}

      <div className="panel">
        <h2>Owner Editor</h2>
        <CodeEditor language={language} value={editorValue} onChange={setEditorValue} />
      </div>

      <div className="panel">
        <h2>Abstracted Code</h2>
        <pre className="output">{abstractedCode || "Upload owner code to generate abstracted code."}</pre>
      </div>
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
