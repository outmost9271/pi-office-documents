import { isToolCallEventType, type ExtensionAPI } from '@earendil-works/pi-coding-agent';
import { fileURLToPath } from 'node:url';
import { statSync, accessSync, constants, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

// Amend only the agent's bash invocation, not process.env, the user's shell or
// the bash tool definition (another extension may supply its own spawnHook).
const bin = fileURLToPath(new URL('../cli/', import.meta.url)).replace(/\/$/, '');
const quote = (v: string) => "'" + v.replaceAll("'", "'\\''") + "'";
const preflight = fileURLToPath(new URL('./docx-preflight.sh', import.meta.url));
const skills = fileURLToPath(new URL('../skills/', import.meta.url));
export default function officeDocuments(pi: ExtensionAPI) {
  if (process.platform !== 'linux' || process.arch !== 'x64') {
    throw new Error('office-documents 的预编译工具仅支持 Linux x86-64。');
  }
  const exe = join(bin, 'docx');
  if (statSync(exe).size !== 112343360) {
    throw new Error(`cli/docx 不完整。请在插件仓库运行 git lfs pull，并用 sha256sum -c SHA256SUMS 核验。`);
  }
  for (const name of ['docx', 'docx-render', 'soffice']) accessSync(join(bin, name), constants.X_OK);
  pi.on('tool_call', event => {
    if (isToolCallEventType('bash', event)) {
      event.input.command = `export PATH=${quote(bin)}\${PATH:+:"$PATH"} PI_OFFICE_DOCX_PREFLIGHT=${quote(preflight)}\n${event.input.command}`;
    }
  });
  const afterLoad = readFileSync(new URL('./after-load.txt', import.meta.url), 'utf8').trim();
  pi.on('tool_result', (event, ctx) => {
    if (event.toolName !== 'read' || event.isError || typeof event.input.path !== 'string') return;
    const path = resolve(ctx.cwd, event.input.path.replace(/^@/, ''));
    if (['docx-cli','docx-render','soffice','office-workflow'].some(name => path === join(skills, name, 'SKILL.md'))) {
      const text = path === join(skills, 'docx-cli/SKILL.md') ? afterLoad : afterLoad.split('\n')[0];
      return {content: [...event.content, {type: 'text' as const, text}]};
    }
  });
  const routing = readFileSync(new URL('./routing.txt', import.meta.url), 'utf8').trim();
  pi.on('before_agent_start', event => {
    event.systemPromptOptions.sections.office_document_workflows = routing;
  });
}
