// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract CodeAuditRegistry {
    struct Version { string projectId; bytes32 codeHash; address submitter; uint256 createdAt; }
    uint256 public nextVersionId;
    mapping(uint256 => Version) public versions;
    event VersionRecorded(uint256 indexed versionId, string projectId, bytes32 indexed codeHash, address indexed submitter);

    function recordVersion(string calldata projectId, bytes32 codeHash) external returns (uint256 versionId) {
        versionId = nextVersionId++;
        versions[versionId] = Version(projectId, codeHash, msg.sender, block.timestamp);
        emit VersionRecorded(versionId, projectId, codeHash, msg.sender);
    }
}
