import { useEffect, useMemo, useState } from "react";
import CodeEditor from "./CodeEditor";
import { getAbstractedCode, getInvitations, getProjects, respondToInvitation, submitCode, uploadCode } from "../services/api";
import { anchorCodeVersion, auditEnabled, hashSourceCode } from "../services/sepoliaAudit";

function inferLanguage(filename = "") {
  const lowered = filename.toLowerCase();

  if (lowered.endsWith(".js") || lowered.endsWith(".jsx")) {
    return "javascript";
  }
  if (lowered.endsWith(".java")) {
    return "java";
  }
  return "python";
}

function downloadTextFile(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function CollaboratorWorkspace() {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState("");
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [invitations, setInvitations] = useState([]);
  const [editorValue, setEditorValue] = useState("");
  const [abstractedCode, setAbstractedCode] = useState("");
  const [language, setLanguage] = useState("python");
  const [downloadFilename, setDownloadFilename] = useState("abstracted_code.txt");
  const [selectedFile, setSelectedFile] = useState(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const selectedProject = useMemo(
    () => projects.find((project) => project._id === projectId),
    [projects, projectId]
  );

  useEffect(() => {
    let ignore = false;

    async function loadProjects() {
      setProjectsLoading(true);
      try {
        const [response, invitationResponse] = await Promise.all([getProjects(), getInvitations()]);
        if (ignore) {
          return;
        }

        setProjects(response);
        setInvitations(invitationResponse);
        if (response[0]?._id) {
          setProjectId(response[0]._id);
        }
      } catch (loadError) {
        if (!ignore) {
          setError(loadError?.response?.data?.message || loadError.message || "Unable to load projects");
        }
      } finally {
        if (!ignore) {
          setProjectsLoading(false);
        }
      }
    }

    loadProjects();
    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    let ignore = false;

    async function loadAbstractedCode() {
      if (!projectId) {
        setAbstractedCode("");
        setEditorValue("");
        setDownloadFilename("abstracted_code.txt");
        return;
      }

      setLoading(true);
      setError("");
      setStatus("");
      try {
        const response = await getAbstractedCode(projectId);
        if (ignore) {
          return;
        }

        const nextCode = response.abstractedCode || "";
        setAbstractedCode(nextCode);
        setEditorValue(nextCode);
        setLanguage(response.language || "python");
        setDownloadFilename(response.filename ? `abstracted_${response.filename}` : "abstracted_code.txt");
        setStatus("Abstracted code loaded into editor");
      } catch (loadError) {
        if (!ignore) {
          setAbstractedCode("");
          setEditorValue("");
          setError(loadError?.response?.data?.message || loadError.message || "Unable to load abstracted code");
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    }

    loadAbstractedCode();
    return () => {
      ignore = true;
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

  function handleInvitation(invitationId, status) {
    return runAction(async () => {
      await respondToInvitation(invitationId, status);
      setInvitations((current) => current.filter((item) => item._id !== invitationId));
      if (status === "accepted") {
        const updatedProjects = await getProjects();
        setProjects(updatedProjects);
        if (updatedProjects[0]?._id) {
          setProjectId((current) => current || updatedProjects[0]._id);
        }
        setStatus("Invitation accepted. The project is now available.");
      } else {
        setStatus("Invitation declined.");
      }
    });
  }

  function handleDownloadAbstractedCode() {
    if (!abstractedCode) {
      setError("No abstracted code available to download");
      return;
    }

    downloadTextFile(downloadFilename, abstractedCode);
    setStatus("Abstracted code downloaded");
  }

  function handleSubmitForReview() {
    return runAction(async () => {
      if (!projectId) {
        throw new Error("Select a project first");
      }
      if (!selectedProject?.ownerId) {
        throw new Error("Project owner not found. Ask owner to recreate/select project.");
      }

      const sourceForUpload = selectedFile ? await selectedFile.text() : editorValue;
      let blockchainTxHash = "";
      if (auditEnabled()) {
        const codeHash = await hashSourceCode(sourceForUpload);
        const chain = await anchorCodeVersion({ projectId, codeHash });
        blockchainTxHash = chain.transactionHash;
      }

      let uploadResponse;
      if (selectedFile) {
        const formData = new FormData();
        formData.append("projectId", projectId);
        formData.append("language", inferLanguage(selectedFile.name));
        formData.append("filename", selectedFile.name);
        formData.append("blockchainTxHash", blockchainTxHash);
        formData.append("sourceCodeFile", selectedFile);
        uploadResponse = await uploadCode(formData);
      } else {
        uploadResponse = await uploadCode({
          projectId,
          language,
          filename: "collaborator_edit.txt",
          code: editorValue,
          blockchainTxHash
        });
      }

      await submitCode({
        codeFileId: uploadResponse._id,
        approverId: selectedProject.ownerId,
        notes: "Collaborator submitted code for owner review",
        // A selected file is already the complete source upload. Passing the
        // previous editor value here would overwrite it during reconstruction.
        editedCode: selectedFile ? "" : editorValue
      });

      setAbstractedCode(uploadResponse.abstractedCode || "");
      setEditorValue(uploadResponse.abstractedCode || editorValue);
      setDownloadFilename(uploadResponse.filename ? `abstracted_${uploadResponse.filename}` : "abstracted_code.txt");
      setLanguage(uploadResponse.language || language);
      setStatus("Code uploaded and submitted for owner review. Owner side updates automatically.");
    });
  }

  return (
    <section className="workspace-grid collaborator-grid">
      {invitations.length ? (
        <div className="panel panel-full collab-invitations">
          <h2>Project Invitations</h2>
          {invitations.map((invitation) => (
            <div className="invitation-row" key={invitation._id}>
              <div>
                <strong>{invitation.projectId?.name || "Project"}</strong>
                <p className="helper-text">Invited by {invitation.inviterId?.name || "Project owner"}</p>
              </div>
              <div className="button-row">
                <button type="button" onClick={() => handleInvitation(invitation._id, "accepted")} disabled={loading}>Accept</button>
                <button type="button" className="button-secondary" onClick={() => handleInvitation(invitation._id, "rejected")} disabled={loading}>Decline</button>
              </div>
            </div>
          ))}
        </div>
      ) : null}
      <div className="panel collab-project-panel">
        <h2>Project Work</h2>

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
          <p className="status error">No project is connected to your account yet.</p>
        ) : null}

        <div className="button-row">
          <button type="button" onClick={handleDownloadAbstractedCode} disabled={loading || !abstractedCode}>
            Download Abstracted Code
          </button>
        </div>

        <label>
          Select File To Upload
          <input type="file" onChange={(event) => setSelectedFile(event.target.files?.[0] || null)} />
        </label>

        <div className="button-row">
          <button type="button" onClick={handleSubmitForReview} disabled={loading || !projectId}>
            Submit To Owner
          </button>
        </div>

        {status ? <p className="status ok">{status}</p> : null}
        {error ? <p className="status error">{error}</p> : null}
      </div>

      <div className="panel collab-editor-panel">
        <h2>Code Editor</h2>
        <CodeEditor language={language} value={editorValue} onChange={setEditorValue} />
      </div>
    </section>
  );
}
