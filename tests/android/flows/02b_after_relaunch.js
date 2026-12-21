module.exports = async (a) => {
    a.note(`after force-stop + relaunch: ${await a.url()}`);
    a.note(`storage: ${await a.js("return JSON.stringify({ls: Object.keys(localStorage), idb: (await indexedDB.databases()).map(d=>d.name)})")}`);
    await a.shot("01-authentication/07_session_after_kill_immediately_after_login");
};
