// ==UserScript==
// @name         Market Desk: read my Marwadi tables
// @namespace    market-desk
// @version      1.0
// @description  Read-only. Copies the tables on screen to the Market Desk dashboard on this PC. Never clicks or types.
// @match        https://connect.marwadionline.com/*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// ==/UserScript==

(function () {
  'use strict';
  const TOKEN = '__TOKEN__';
  const URL = 'http://127.0.0.1:__PORT__/capture';
  let last = '';

  const text = (node) => (node.innerText || '').trim().replace(/\s+/g, ' ');

  function tables() {
    const out = [];
    document.querySelectorAll('table, [role="grid"], [role="table"]').forEach((table) => {
      const rows = [...table.querySelectorAll('tr, [role="row"]')]
        .map((row) => [...row.querySelectorAll('th, td, [role="columnheader"], [role="gridcell"], [role="cell"]')].map(text))
        .filter((cells) => cells.length > 1);
      if (rows.length > 1) out.push(rows);
    });
    return out;
  }

  function send() {
    const found = tables();
    const key = JSON.stringify(found);
    if (!found.length || key === last) return;
    GM_xmlhttpRequest({
      method: 'POST',
      url: URL,
      headers: { 'Content-Type': 'application/json', 'X-Desk-Token': TOKEN },
      data: JSON.stringify({ title: location.pathname, tables: found, holdings: /portfolio|holding/i.test(location.pathname) }),
      onload: (res) => { if (res.status === 200) last = key; },
    });
  }

  setInterval(send, 10000);
})();
