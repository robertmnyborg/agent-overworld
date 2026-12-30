// The Claude login warning, on every Overworld page: a strip (on top; List pins it to the bottom) from 7 days before the login ends until it is renewed. The server writes the words.
(() => {
  const strip = document.createElement("div");
  strip.id = "login"; strip.hidden = true; strip.setAttribute("role", "status");
  strip.style.cssText = "flex:none;padding:10px 16px;background:#ffd666;color:#2b1d00;font:600 14px/20px system-ui,sans-serif";
  document.body.prepend(strip);
  const check = async () => {
    try {
      const { warning } = await (await fetch("/api/login")).json();
      strip.hidden = !warning;
      if (strip.textContent !== (warning || "")) strip.textContent = warning || "";
    } catch (e) { console.warn("login check failed", e); } // server down: each page already says so
  };
  check(); setInterval(check, 60000);
})();
