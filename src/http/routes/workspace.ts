import * as vscode from 'vscode';
import type { ServerResponse } from 'http';
import { writeJson } from '../utils';

interface WorkspaceResponse {
  readonly path: string | null;
  readonly folders: readonly { path: string; name?: string }[];
}

export const handleWorkspaceRequest = async (res: ServerResponse): Promise<void> => {
  const folders = vscode.workspace.workspaceFolders ?? [];
  const first = folders[0];
  const path = first?.uri.fsPath ?? null;

  const response: WorkspaceResponse = {
    path,
    folders: folders.map((f) => ({
      path: f.uri.fsPath,
      name: f.name,
    })),
  };

  writeJson(res, 200, response);
};
