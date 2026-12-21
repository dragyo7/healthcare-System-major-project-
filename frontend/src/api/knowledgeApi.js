import { resilientFetch } from "./client";

// Knowledge Management (DEC-089). The server checks every permission; the page only hides what would be refused.
const LONG = { timeoutMs: 10 * 60 * 1000 }; // fetching a page, previews and publication take longer than a minute
const post = (path, body, opts = {}) => resilientFetch(path, { method: "POST", body: JSON.stringify(body || {}), ...opts });

export const knowledgeApi = {
  me: () => resilientFetch("/knowledge/me"),
  stats: () => resilientFetch("/knowledge/stats"),
  proposals: () => resilientFetch("/knowledge/proposals"),
  proposal: (id) => resilientFetch(`/knowledge/proposals/${id}`),
  create: (body) => post("/knowledge/proposals", body, LONG),
  redraft: (id, body) => post(`/knowledge/proposals/${id}/redraft`, body, LONG),
  submit: (id) => post(`/knowledge/proposals/${id}/submit`, {}, LONG),
  withdraw: (id) => post(`/knowledge/proposals/${id}/withdraw`),
  preview: (id, question) => post(`/knowledge/proposals/${id}/preview`, { question }, LONG),
  approve: (id, note) => post(`/knowledge/proposals/${id}/approve`, { note }),
  reject: (id, note) => post(`/knowledge/proposals/${id}/reject`, { note }),
  publish: (ids) => post("/knowledge/publish", { proposal_ids: ids }, LONG),
  versions: () => resilientFetch("/knowledge/versions"),
  rollback: (version, reason, emergency) => post(`/knowledge/versions/${version}/rollback`, { reason, emergency }, LONG),
  audit: () => resilientFetch("/knowledge/audit"),
  publishers: () => resilientFetch("/knowledge/trusted-publishers"),
  addPublisher: (body) => post("/knowledge/trusted-publishers", body),
  removePublisher: (domain) => resilientFetch(`/knowledge/trusted-publishers/${encodeURIComponent(domain)}`, { method: "DELETE" }),
};
