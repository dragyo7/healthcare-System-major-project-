const fs = require('fs');
const filePath = 'frontend/src/pages/Patient/Assistant.jsx';
let content = fs.readFileSync(filePath, 'utf8');

// 1. Update catch block
const oldCatch = `    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: \`Unable to evaluate post-discharge query safely: \${err.message}. If experiencing severe discomfort, seek urgent emergency care.\`,
          status: "system_error",
          is_error: true,
        },
      ]);
    } finally {`;

const newCatch = `    } catch (err) {
      const isNet = err.isNetworkError || err.status === 0 || (typeof err.message === "string" && (err.message.includes("fetch") || err.message.includes("Failed") || err.message.includes("unreachable")));
      const isTimeout = err.isTimeout || err.status === 504;
      const isAuth = err.isAuthError || err.status === 401 || err.status === 403;

      let userMsg = "Technical communication error: Unable to contact the clinical gateway.";
      let errStatus = "transport_error";

      if (isNet) {
        userMsg = "Connection to the hospital EHR gateway failed (service offline or ports unreachable). Please verify the backend service is running.";
        errStatus = "transport_offline";
      } else if (isTimeout) {
        userMsg = "The clinical reasoning engine request timed out (>60s). Please retry your question.";
        errStatus = "gateway_timeout";
      } else if (isAuth) {
        userMsg = "Your clinical session has expired. Please sign in again to review post-discharge care instructions.";
        errStatus = "authentication_required";
      } else if (err.message) {
        userMsg = \`Technical gateway error: \${err.message}.\`;
        errStatus = "technical_error";
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: \`\${userMsg} (If you are experiencing acute physical distress, please seek immediate emergency care.)\`,
          status: errStatus,
          is_technical_error: true,
          failed_query: textToSend,
        },
      ]);
    } finally {`;

const normalize = s => s.replace(/\r\n/g, '\n');
if (normalize(content).includes(normalize(oldCatch))) {
  content = normalize(content).replace(normalize(oldCatch), normalize(newCatch));
  console.log('Patch 1: Catch block replaced successfully.');
} else {
  console.log('Patch 1: Catch block not found.');
}

// 2. Update badge rendering
const oldBadge = `                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-600 border border-amber-500/20 font-semibold">
                          <ShieldAlert className="w-3.5 h-3.5" />
                          Safety Policy Enforced: Answer Withheld ({msg.status})
                        </span>
                      )}`;

const newBadge = `                      ) : msg.is_technical_error || msg.status?.includes("transport") || msg.status?.includes("timeout") || msg.status === "technical_error" ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-rose-500/10 text-rose-600 border border-rose-500/20 font-semibold">
                          <AlertTriangle className="w-3.5 h-3.5" />
                          Service Unavailable ({msg.status})
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-600 border border-amber-500/20 font-semibold">
                          <ShieldAlert className="w-3.5 h-3.5" />
                          Safety Policy Enforced: Answer Withheld ({msg.status})
                        </span>
                      )}`;

if (normalize(content).includes(normalize(oldBadge))) {
  content = normalize(content).replace(normalize(oldBadge), normalize(newBadge));
  console.log('Patch 2: Badge rendering updated.');
} else {
  console.log('Patch 2: Badge rendering not found.');
}

// 3. Retry button
const oldRetry = `{msg.is_network_error && msg.failed_query && (`;
const newRetry = `{(msg.is_network_error || msg.is_technical_error || msg.failed_query) && msg.failed_query && (`;
if (normalize(content).includes(normalize(oldRetry))) {
  content = normalize(content).replace(normalize(oldRetry), normalize(newRetry));
  console.log('Patch 3: Retry button updated.');
}

content = content.replace(/\r?\n/g, '\r\n');
fs.writeFileSync(filePath, content, 'utf8');
console.log('Assistant.jsx patched and saved.');
