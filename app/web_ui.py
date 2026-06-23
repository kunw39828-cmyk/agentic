CHAT_APP_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>驴蛋儿旅行</title>
  <style>
    :root {
      --bg-top: #a8d7fb;
      --bg-bottom: #f6efe2;
      --shell: rgba(255, 251, 245, 0.82);
      --panel: rgba(255, 255, 255, 0.9);
      --border: rgba(138, 176, 207, 0.22);
      --text: #1f2a37;
      --muted: #7e91a7;
      --accent: #50b6f4;
      --accent-deep: #3399dc;
      --shadow-lg: 0 28px 60px rgba(76, 133, 182, 0.18);
      --shadow-md: 0 16px 32px rgba(108, 152, 191, 0.12);
      --radius-xl: 30px;
      --radius-lg: 22px;
      --radius-md: 18px;
      --radius-sm: 14px;
      --font-ui: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    }

    * { box-sizing: border-box; }
    html, body { margin: 0; min-height: 100%; font-family: var(--font-ui); color: var(--text); }

    body {
      min-height: 100vh;
      background:
        radial-gradient(circle at top left, rgba(255, 248, 234, 0.72), transparent 26%),
        linear-gradient(180deg, var(--bg-top) 0%, #d9effd 18%, var(--bg-bottom) 100%);
      padding: 14px;
    }

    body::before {
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background:
        linear-gradient(rgba(255, 255, 255, 0.12) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.12) 1px, transparent 1px);
      background-size: 36px 36px;
      mask-image: linear-gradient(180deg, rgba(0, 0, 0, 0.36), transparent 78%);
    }

    .app-shell {
      width: min(1480px, calc(100vw - 28px));
      min-height: calc(100vh - 28px);
      margin: 0 auto;
      display: grid;
      grid-template-columns: 170px minmax(0, 1fr) 360px;
      gap: 14px;
      padding: 16px;
      border: 1px solid rgba(255, 255, 255, 0.55);
      border-radius: 34px;
      background: var(--shell);
      backdrop-filter: blur(18px);
      box-shadow: var(--shadow-lg);
      position: relative;
      overflow: hidden;
    }

    .app-shell::after {
      content: "";
      position: absolute;
      inset: 10px;
      border-radius: 28px;
      border: 1px solid rgba(120, 173, 215, 0.1);
      pointer-events: none;
    }

    .sidebar, .workspace, .assistant { min-width: 0; }

    .sidebar {
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(255, 251, 246, 0.84));
      border: 1px solid rgba(255, 255, 255, 0.7);
      border-radius: 28px;
      padding: 22px 14px;
      box-shadow: var(--shadow-md);
      display: flex;
      flex-direction: column;
      gap: 26px;
    }

    .brand { padding: 2px 10px 0; }
    .brand-badge {
      width: 48px;
      height: 48px;
      border-radius: 16px;
      background: linear-gradient(135deg, #67c4ff, #34a4eb);
      display: grid;
      place-items: center;
      color: #fff;
      font-size: 22px;
      box-shadow: 0 16px 28px rgba(52, 164, 235, 0.25);
      margin-bottom: 14px;
    }
    .brand h1 { margin: 0; font-size: 28px; line-height: 1.1; font-weight: 800; letter-spacing: 0.3px; }
    .brand p { margin: 8px 0 0; color: var(--muted); font-size: 12px; line-height: 1.7; }

    .nav { display: grid; gap: 10px; }
    .nav-item {
      width: 100%;
      border: none;
      border-radius: 16px;
      padding: 14px;
      text-align: left;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      background: transparent;
      color: #4b5f73;
      cursor: pointer;
      transition: transform .18s ease, background .18s ease, color .18s ease, box-shadow .18s ease;
      font: inherit;
    }
    .nav-item:hover { transform: translateY(-1px); background: rgba(80, 182, 244, 0.08); }
    .nav-item.active {
      background: linear-gradient(135deg, #60c0fa, #3aa8ea);
      color: #fff;
      box-shadow: 0 16px 30px rgba(58, 168, 234, 0.22);
    }
    .nav-main { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .nav-icon {
      width: 24px;
      height: 24px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      background: rgba(80, 182, 244, 0.12);
      color: var(--accent-deep);
      flex: 0 0 24px;
      font-size: 12px;
      font-weight: 700;
    }
    .nav-item.active .nav-icon { background: rgba(255, 255, 255, 0.18); color: #fff; }
    .nav-label { min-width: 0; display: grid; gap: 2px; }
    .nav-label strong { font-size: 14px; font-weight: 700; }
    .nav-label span { font-size: 11px; opacity: 0.82; }
    .nav-arrow { font-size: 16px; opacity: 0.7; }
    .sidebar-foot { margin-top: auto; padding: 0 10px; }
    .tiny-card {
      border-radius: 18px;
      padding: 14px;
      background: rgba(246, 251, 255, 0.8);
      border: 1px solid rgba(134, 183, 218, 0.18);
      color: var(--muted);
      font-size: 12px;
      line-height: 1.7;
    }

    .workspace { display: grid; grid-template-rows: auto minmax(0, 1fr); gap: 16px; }
    .workspace-content {
      min-height: 0;
      display: grid;
    }
    .workspace-view {
      min-height: 0;
      display: none;
      gap: 16px;
      align-content: start;
    }
    .workspace-view.active { display: grid; }
    .topbar, .hero, .panel, .assistant {
      background: var(--panel);
      border: 1px solid rgba(255, 255, 255, 0.72);
      box-shadow: var(--shadow-md);
    }

    .topbar {
      border-radius: 28px;
      padding: 16px 18px;
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .search-wrap { flex: 1; position: relative; }
    .search-wrap input {
      width: 100%;
      height: 46px;
      border: 1px solid rgba(142, 185, 214, 0.18);
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.92);
      padding: 0 18px 0 44px;
      font: inherit;
      color: var(--text);
      outline: none;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
    }
    .search-wrap::before {
      content: "⌕";
      position: absolute;
      left: 16px;
      top: 11px;
      color: #9ab0c4;
      font-size: 18px;
    }
    .top-actions { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
    .icon-btn, .avatar-chip {
      width: 40px;
      height: 40px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid rgba(146, 186, 214, 0.18);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
    }
    .icon-btn { color: #6687a4; font-size: 16px; }
    .avatar-chip {
      background: linear-gradient(135deg, #ffd89e, #f2a46c);
      color: #71431d;
      font-weight: 700;
      font-size: 14px;
      border: 2px solid rgba(255, 255, 255, 0.7);
    }

    .hero {
      border-radius: 28px;
      padding: 22px 24px 24px;
      display: grid;
      gap: 18px;
      background:
        radial-gradient(circle at top right, rgba(255, 236, 198, 0.75), transparent 26%),
        linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(251, 248, 241, 0.88));
    }
    .hero-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; }
    .hero-copy { min-width: 0; display: grid; gap: 10px; }
    .hero-copy h2 { margin: 0; font-size: 28px; line-height: 1.25; letter-spacing: 0.2px; }
    .hero-copy p { margin: 0; max-width: 720px; color: var(--muted); font-size: 14px; line-height: 1.8; }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      white-space: nowrap;
      padding: 10px 14px;
      border-radius: 999px;
      background: rgba(240, 250, 255, 0.86);
      border: 1px solid rgba(131, 186, 224, 0.2);
      color: #5b82a1;
      font-size: 12px;
      font-weight: 600;
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #31c47a;
      box-shadow: 0 0 0 5px rgba(49, 196, 122, 0.16);
    }
    .quick-row, .chat-quick { display: flex; flex-wrap: wrap; gap: 10px; }
    .quick-chip {
      border: 1px solid rgba(118, 190, 235, 0.18);
      background: rgba(255, 255, 255, 0.88);
      border-radius: 999px;
      color: #53718c;
      padding: 10px 14px;
      font-size: 13px;
      cursor: pointer;
      transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
    }
    .quick-chip:hover {
      transform: translateY(-1px);
      border-color: rgba(80, 182, 244, 0.34);
      box-shadow: 0 10px 18px rgba(113, 170, 211, 0.12);
    }
    .tool-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }
    .form-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
    }
    .field {
      display: grid;
      gap: 8px;
    }
    .field-wide {
      grid-column: 1 / -1;
    }
    .field label {
      font-size: 12px;
      font-weight: 700;
      color: #557490;
    }
    .field input,
    .field select,
    .field textarea {
      width: 100%;
      border: 1px solid rgba(126, 188, 230, 0.2);
      background: rgba(255, 255, 255, 0.92);
      color: var(--text);
      border-radius: 14px;
      padding: 12px 14px;
      font: inherit;
      outline: none;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88);
    }
    .field textarea {
      min-height: 110px;
      resize: vertical;
      line-height: 1.7;
    }
    .field-help {
      color: var(--muted);
      font-size: 11px;
      line-height: 1.7;
    }
    .tool-card {
      border-radius: 22px;
      padding: 18px;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid rgba(152, 195, 224, 0.18);
      display: grid;
      gap: 14px;
      box-shadow: 0 12px 24px rgba(111, 161, 201, 0.08);
    }
    .tool-card h4 {
      margin: 0;
      font-size: 18px;
    }
    .tool-card p {
      margin: 0;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.8;
    }
    .tool-list {
      display: grid;
      gap: 10px;
    }
    .tool-item {
      border-radius: 16px;
      background: rgba(247, 252, 255, 0.86);
      border: 1px solid rgba(130, 186, 224, 0.16);
      padding: 12px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .tool-item strong {
      font-size: 13px;
      display: block;
      margin-bottom: 4px;
    }
    .tool-item span {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.6;
    }
    .mini-btn {
      border: 1px solid rgba(126, 188, 230, 0.2);
      background: rgba(255, 255, 255, 0.92);
      color: #477192;
      border-radius: 12px;
      padding: 9px 12px;
      font: inherit;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
    }
    .note-panel {
      border-radius: 18px;
      padding: 16px;
      background: rgba(245, 251, 255, 0.78);
      border: 1px solid rgba(137, 186, 219, 0.16);
      display: grid;
      gap: 8px;
    }
    .note-panel strong {
      font-size: 14px;
    }
    .note-panel span {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.75;
    }
    .editor-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .editor-chip {
      border: 1px solid rgba(126, 188, 230, 0.2);
      background: rgba(255, 255, 255, 0.92);
      color: #477192;
      border-radius: 999px;
      padding: 10px 14px;
      font: inherit;
      font-size: 12px;
      cursor: pointer;
    }
    .composer-tip {
      border-radius: 16px;
      background: rgba(248, 252, 255, 0.72);
      border: 1px dashed rgba(137, 186, 219, 0.24);
      padding: 14px;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.75;
    }
    .status-box {
      border-radius: 16px;
      padding: 14px;
      background: rgba(248, 252, 255, 0.72);
      border: 1px solid rgba(137, 186, 219, 0.18);
      color: #577896;
      font-size: 12px;
      line-height: 1.75;
    }
    .status-box strong {
      display: block;
      color: var(--text);
      font-size: 14px;
      margin-bottom: 6px;
    }

    .dashboard {
      min-height: 0;
      display: grid;
      grid-template-columns: minmax(0, 1.18fr) minmax(300px, 0.82fr);
      gap: 16px;
    }
    .main-column, .side-column {
      min-height: 0;
      display: grid;
      gap: 16px;
      align-content: start;
    }

    .panel { border-radius: 26px; min-width: 0; }
    .card-panel, .summary-card { padding: 18px; display: grid; gap: 16px; }
    .section-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .section-head h3 { margin: 0; font-size: 22px; }
    .section-head p { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
    .ghost-btn {
      border: 1px solid rgba(119, 188, 232, 0.2);
      background: rgba(245, 251, 255, 0.86);
      color: #6990b0;
      border-radius: 999px;
      padding: 9px 14px;
      font: inherit;
      font-size: 12px;
      cursor: pointer;
    }
    .tab-row { display: flex; gap: 10px; flex-wrap: wrap; }
    .tab-chip { border: none; background: transparent; color: #99aabd; font: inherit; font-size: 12px; padding: 0; }
    .tab-chip.active { color: var(--text); font-weight: 700; }

    .card-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }
    .city-card {
      border-radius: 22px;
      overflow: hidden;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid rgba(152, 195, 224, 0.18);
      display: grid;
      grid-template-rows: 138px auto;
      box-shadow: 0 12px 24px rgba(111, 161, 201, 0.08);
      transition: transform .22s ease, box-shadow .22s ease;
      cursor: pointer;
    }
    .city-card:hover { transform: translateY(-2px); box-shadow: 0 18px 28px rgba(111, 161, 201, 0.14); }
    .city-card:focus-visible {
      outline: 3px solid rgba(80, 182, 244, 0.32);
      outline-offset: 3px;
    }
    .city-cover { position: relative; overflow: hidden; }
    .city-cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .city-tag {
      position: absolute;
      right: 10px;
      top: 10px;
      padding: 6px 10px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.8);
      backdrop-filter: blur(8px);
      color: #77a7ca;
      font-size: 11px;
      font-weight: 700;
    }
    .city-body { padding: 14px 14px 16px; display: grid; gap: 10px; }
    .city-body strong { font-size: 14px; line-height: 1.55; }
    .city-body p { margin: 0; font-size: 12px; line-height: 1.7; color: var(--muted); }
    .city-meta {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      color: #a1b0be;
      font-size: 11px;
    }
    .city-meta span { display: inline-flex; align-items: center; gap: 5px; }

"""

CHAT_APP_HTML += """
    .summary-banner {
      border-radius: 22px;
      padding: 16px;
      background:
        radial-gradient(circle at top right, rgba(118, 198, 243, 0.16), transparent 34%),
        linear-gradient(180deg, rgba(245, 252, 255, 0.96), rgba(255, 248, 242, 0.88));
      border: 1px solid rgba(132, 187, 223, 0.18);
    }
    .summary-banner strong {
      display: block;
      font-size: 18px;
      line-height: 1.55;
      margin-bottom: 6px;
    }
    .summary-banner span { color: var(--muted); font-size: 13px; line-height: 1.75; }

    .stats {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    .stat {
      border-radius: 18px;
      padding: 14px;
      background: rgba(247, 251, 255, 0.86);
      border: 1px solid rgba(130, 186, 224, 0.16);
      display: grid;
      gap: 6px;
    }
    .stat label { font-size: 12px; color: var(--muted); }
    .stat strong { font-size: 20px; }

    .memory-list, .route-list, .actions { display: grid; gap: 10px; }
    .memory-item, .route-item {
      border-radius: 16px;
      padding: 12px 14px;
      background: rgba(255, 255, 255, 0.78);
      border: 1px solid rgba(143, 190, 220, 0.14);
      font-size: 13px;
      line-height: 1.7;
    }
    .route-item { display: flex; align-items: flex-start; gap: 10px; }
    .route-index {
      width: 28px;
      height: 28px;
      flex: 0 0 28px;
      border-radius: 50%;
      background: linear-gradient(135deg, #61c0fb, #39a8e9);
      color: #fff;
      display: grid;
      place-items: center;
      font-size: 12px;
      font-weight: 700;
      margin-top: 1px;
    }
    .route-copy { display: grid; gap: 4px; min-width: 0; }
    .route-copy strong { font-size: 13px; line-height: 1.5; }
    .route-copy span { color: var(--muted); font-size: 12px; line-height: 1.65; }

    .action-btn {
      width: 100%;
      border: 1px solid rgba(126, 188, 230, 0.2);
      background: rgba(247, 252, 255, 0.88);
      color: #477192;
      border-radius: 16px;
      padding: 13px 14px;
      font: inherit;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      transition: transform .18s ease, box-shadow .18s ease, opacity .18s ease;
    }
    .action-btn:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 14px 22px rgba(116, 172, 210, 0.12); }
    .action-btn:disabled { opacity: 0.5; cursor: not-allowed; }

    .placeholder {
      border-radius: 16px;
      border: 1px dashed rgba(137, 186, 219, 0.28);
      background: rgba(248, 252, 255, 0.7);
      min-height: 110px;
      padding: 16px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.75;
      display: grid;
      align-content: center;
    }

    .commute-card { display: none; gap: 12px; }
    .commute-card.visible { display: grid; }
    .commute-head {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
    }
    .commute-head strong { font-size: 16px; }
    .commute-pill {
      border-radius: 999px;
      padding: 7px 12px;
      background: rgba(80, 182, 244, 0.12);
      color: #4f88b0;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }
    .commute-metrics {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }
    .commute-metric {
      border-radius: 16px;
      padding: 12px;
      background: rgba(247, 252, 255, 0.86);
      border: 1px solid rgba(132, 186, 223, 0.16);
      display: grid;
      gap: 4px;
    }
    .commute-metric label { color: var(--muted); font-size: 12px; }
    .commute-metric strong { font-size: 17px; }

    .preview-image {
      width: 100%;
      min-height: 210px;
      max-height: 320px;
      object-fit: cover;
      border-radius: 18px;
      border: 1px solid rgba(132, 186, 223, 0.16);
      display: none;
      background: #eef8ff;
    }
    .mini-log {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.7;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .assistant {
      border-radius: 28px;
      overflow: hidden;
      display: grid;
      grid-template-rows: auto auto minmax(0, 1fr) auto;
      background:
        radial-gradient(circle at top right, rgba(255, 226, 177, 0.42), transparent 22%),
        linear-gradient(180deg, rgba(255, 255, 255, 0.94), rgba(252, 248, 241, 0.88));
    }
    .assistant-top {
      padding: 20px 20px 14px;
      border-bottom: 1px solid rgba(144, 187, 215, 0.14);
      display: grid;
      gap: 14px;
    }
    .assistant-brand { display: flex; align-items: center; gap: 12px; }
    .assistant-logo {
      width: 56px;
      height: 56px;
      border-radius: 18px;
      background: linear-gradient(135deg, #67c4ff, #37aae8);
      color: #fff;
      display: grid;
      place-items: center;
      font-size: 26px;
      box-shadow: 0 18px 30px rgba(58, 168, 234, 0.22);
    }
    .assistant-copy strong { display: block; font-size: 20px; margin-bottom: 4px; }
    .assistant-copy span { color: var(--muted); font-size: 12px; line-height: 1.7; }
    .session-pill {
      padding: 10px 12px;
      border-radius: 14px;
      background: rgba(245, 251, 255, 0.78);
      border: 1px solid rgba(137, 186, 219, 0.16);
      color: #6f8da6;
      font-size: 12px;
    }
    .chat-quick { padding: 0 20px 14px; gap: 8px; }
    .chat-prompt { padding: 9px 12px; font-size: 12px; }

    .messages {
      min-height: 0;
      overflow-y: auto;
      padding: 6px 20px 16px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      scroll-behavior: smooth;
    }
    .message-row {
      display: flex;
      gap: 12px;
      align-items: flex-start;
      animation: rise .26s ease;
    }
    .message-row.user { justify-content: flex-end; }
    .avatar {
      width: 40px;
      height: 40px;
      flex: 0 0 40px;
      border-radius: 14px;
      display: grid;
      place-items: center;
      color: #fff;
      font-size: 16px;
      box-shadow: 0 10px 20px rgba(116, 165, 203, 0.16);
    }
    .avatar.bot { background: linear-gradient(135deg, #69c4fc, #3ca9ea); }
    .avatar.user { background: linear-gradient(135deg, #72d5c7, #47b7a8); }
    .bubble-wrap { max-width: min(100%, 270px); display: grid; gap: 8px; }
    .meta { color: var(--muted); font-size: 11px; padding: 0 2px; }
    .bubble {
      border-radius: 18px;
      padding: 14px 15px;
      background: rgba(255, 255, 255, 0.9);
      border: 1px solid rgba(135, 187, 219, 0.16);
      box-shadow: 0 10px 22px rgba(116, 172, 210, 0.08);
      font-size: 13px;
      line-height: 1.75;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .message-row.user .bubble {
      background: linear-gradient(135deg, #61c0fb, #39a8e9);
      border-color: rgba(57, 168, 233, 0.3);
      color: #fff;
    }

    .composer {
      padding: 16px 18px 18px;
      border-top: 1px solid rgba(144, 187, 215, 0.14);
      background: linear-gradient(180deg, rgba(255, 255, 255, 0), rgba(249, 251, 253, 0.95));
      display: grid;
      gap: 10px;
    }
    .composer-shell {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      align-items: end;
      padding: 12px;
      border-radius: 22px;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid rgba(135, 187, 219, 0.18);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88);
    }
    textarea {
      width: 100%;
      min-height: 78px;
      max-height: 220px;
      resize: none;
      border: none;
      outline: none;
      background: transparent;
      color: var(--text);
      font: inherit;
      line-height: 1.75;
      padding: 2px 2px 0;
    }
    textarea::placeholder { color: #98adc1; }
    .send-btn {
      min-width: 102px;
      height: 48px;
      border: none;
      border-radius: 16px;
      background: linear-gradient(135deg, #65c3fb, #38a8e9);
      color: #fff;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      transition: transform .18s ease, box-shadow .18s ease, opacity .18s ease;
      box-shadow: 0 16px 28px rgba(58, 168, 234, 0.24);
    }
    .send-btn:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 20px 30px rgba(58, 168, 234, 0.28); }
    .send-btn:disabled { opacity: 0.72; cursor: wait; }
    .hint-row {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      color: var(--muted);
      font-size: 11px;
      padding: 0 4px;
    }

    .typing { display: inline-flex; align-items: center; gap: 7px; }
    .typing span {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: rgba(68, 165, 226, 0.6);
      animation: blink 1.2s infinite ease-in-out;
    }
    .typing span:nth-child(2) { animation-delay: .15s; }
    .typing span:nth-child(3) { animation-delay: .3s; }
    @keyframes blink {
      0%, 80%, 100% { opacity: .28; transform: translateY(0); }
      40% { opacity: 1; transform: translateY(-3px); }
    }
    @keyframes rise {
      from { opacity: 0; transform: translateY(8px); }
      to { opacity: 1; transform: translateY(0); }
    }

    .login-overlay {
      position: fixed;
      inset: 0;
      z-index: 2000;
      display: grid;
      place-items: center;
      padding: 24px;
      background:
        radial-gradient(circle at top left, rgba(255, 244, 218, 0.88), transparent 28%),
        linear-gradient(160deg, rgba(168, 215, 251, 0.92), rgba(246, 239, 226, 0.96));
      backdrop-filter: blur(12px);
    }
    .login-overlay.hidden { display: none; }
    .login-card {
      width: min(440px, 100%);
      border-radius: 32px;
      padding: 28px;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid rgba(255, 255, 255, 0.72);
      box-shadow: 0 28px 60px rgba(76, 133, 182, 0.18);
      display: grid;
      gap: 18px;
    }
    .login-head {
      display: grid;
      gap: 10px;
      text-align: left;
    }
    .login-mark {
      width: 56px;
      height: 56px;
      border-radius: 18px;
      display: grid;
      place-items: center;
      background: linear-gradient(135deg, #67c4ff, #34a4eb);
      color: #fff;
      font-size: 24px;
      font-weight: 800;
      box-shadow: 0 16px 28px rgba(52, 164, 235, 0.25);
    }
    .login-head h2 {
      margin: 0;
      font-size: 28px;
      line-height: 1.2;
    }
    .login-head p {
      margin: 0;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.8;
    }
    .login-form {
      display: grid;
      gap: 14px;
    }
    .login-field {
      display: grid;
      gap: 8px;
    }
    .login-field label {
      font-size: 12px;
      font-weight: 700;
      color: #557490;
    }
    .login-field input {
      width: 100%;
      border: 1px solid rgba(126, 188, 230, 0.2);
      background: rgba(255, 255, 255, 0.92);
      color: var(--text);
      border-radius: 16px;
      padding: 13px 14px;
      font: inherit;
      outline: none;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88);
    }
    .login-submit {
      height: 50px;
      border: none;
      border-radius: 16px;
      background: linear-gradient(135deg, #65c3fb, #38a8e9);
      color: #fff;
      font: inherit;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 16px 28px rgba(58, 168, 234, 0.24);
    }
    .login-submit:disabled {
      opacity: 0.72;
      cursor: wait;
    }
    .login-error {
      min-height: 20px;
      color: #d14c4c;
      font-size: 12px;
      line-height: 1.6;
    }
    .login-tips {
      border-radius: 18px;
      padding: 14px;
      background: rgba(245, 251, 255, 0.82);
      border: 1px solid rgba(134, 183, 218, 0.18);
      color: var(--muted);
      font-size: 12px;
      line-height: 1.75;
    }
    .logout-btn {
      border: 1px solid rgba(119, 188, 232, 0.2);
      background: rgba(245, 251, 255, 0.86);
      color: #6990b0;
      border-radius: 999px;
      padding: 9px 14px;
      font: inherit;
      font-size: 12px;
      cursor: pointer;
    }

    @media (max-width: 1320px) {
      .app-shell { grid-template-columns: 160px minmax(0, 1fr); }
      .assistant { grid-column: 1 / -1; min-height: 620px; }
      .dashboard { grid-template-columns: 1fr; }
    }
    @media (max-width: 980px) {
      body { padding: 8px; }
      .app-shell {
        width: calc(100vw - 16px);
        min-height: auto;
        grid-template-columns: 1fr;
        padding: 12px;
      }
      .sidebar { order: -1; }
      .topbar, .hero, .assistant, .panel { border-radius: 24px; }
      .card-grid { grid-template-columns: 1fr 1fr; }
    }
    @media (max-width: 720px) {
      .card-grid, .stats, .commute-metrics, .composer-shell, .tool-grid { grid-template-columns: 1fr; }
      .topbar, .hero, .assistant-top, .messages, .composer, .card-panel, .summary-card {
        padding-left: 14px;
        padding-right: 14px;
      }
      .dashboard { gap: 12px; }
      .hero-top, .section-head { flex-direction: column; align-items: flex-start; }
      .search-wrap input { height: 42px; }
      .topbar { flex-wrap: wrap; }
      .bubble-wrap { max-width: 100%; }
    }
  </style>
</head>
<body>
  <div class="login-overlay" id="login-overlay">
    <div class="login-card">
      <div class="login-head">
        <div class="login-mark">驴</div>
        <h2>登录驴蛋儿</h2>
        <p>先登录，再进入大学生旅行规划工作台。登录后即可使用路线生成、行李清单和行程编辑功能。</p>
      </div>
      <form class="login-form" id="login-form">
        <div class="login-field">
          <label for="login-username">账号</label>
          <input id="login-username" name="username" type="text" placeholder="请输入账号" autocomplete="username" />
        </div>
        <div class="login-field">
          <label for="login-password">密码</label>
          <input id="login-password" name="password" type="password" placeholder="请输入密码" autocomplete="current-password" />
        </div>
        <div class="login-error" id="login-error"></div>
        <button class="login-submit" id="login-submit" type="submit">登录进入</button>
      </form>
      <div class="login-tips">默认演示账号：`admin` ，默认演示密码：`123456`。后面我也可以继续帮你接真正的用户系统。</div>
    </div>
  </div>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-badge">驴</div>
        <h1>驴蛋儿旅行</h1>
        <p>用自然语言生成路线、地图和路书的旅行助手。</p>
      </div>

      <nav class="nav" aria-label="主导航">
        <button class="nav-item active" type="button" data-view="planner">
          <span class="nav-main">
            <span class="nav-icon">AI</span>
            <span class="nav-label">
              <strong>AI 行程生成</strong>
              <span>路线规划</span>
            </span>
          </span>
          <span class="nav-arrow">›</span>
        </button>
        <button class="nav-item" type="button" data-view="packing">
          <span class="nav-main">
            <span class="nav-icon">包</span>
            <span class="nav-label">
              <strong>AI 行李生成</strong>
              <span>清单建议</span>
            </span>
          </span>
          <span class="nav-arrow">›</span>
        </button>
        <button class="nav-item" type="button" data-view="editor">
          <span class="nav-main">
            <span class="nav-icon">编</span>
            <span class="nav-label">
              <strong>行程编辑器</strong>
              <span>二次调整</span>
            </span>
          </span>
          <span class="nav-arrow">›</span>
        </button>
      </nav>

      <div class="sidebar-foot">
        <div class="tiny-card">左边是灵感入口，右边是 AI 助手。你可以直接说预算、城市、偏好和出发点。</div>
      </div>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <div class="search-wrap">
          <input type="text" value="" placeholder="搜索城市、景点、需求关键词" aria-label="搜索旅行需求" />
        </div>
        <div class="top-actions">
          <div class="icon-btn" title="提醒">🔔</div>
          <div class="icon-btn" title="收藏">♡</div>
          <div class="avatar-chip" id="user-chip" title="当前用户">WK</div>
          <button class="logout-btn" id="logout-btn" type="button">退出登录</button>
        </div>
      </header>

      <div class="workspace-content">
        <section class="workspace-view active" id="view-planner">
          <section class="hero">
            <div class="hero-top">
              <div class="hero-copy">
                <h2>把一句自然话，变成一套能落地的旅行方案。</h2>
                <p>像聊天一样告诉驴蛋儿你的预算、想去哪里、想拍照还是想吃饭，它会帮你记住偏好，整理路线，并在需要时生成动态地图和路书。</p>
              </div>
              <div class="status-pill">
                <span class="status-dot"></span>
                <span id="mode-pill">正在检查模型状态</span>
              </div>
            </div>
            <div class="quick-row">
              <button class="quick-chip" data-prompt="武汉一日游，预算 200，想拍照和吃本地美食">武汉一日游</button>
              <button class="quick-chip" data-prompt="预算 80，尽量免费景点，适合傍晚散步">低预算路线</button>
              <button class="quick-chip" data-prompt="我现在从武汉东站出发，去黄鹤楼怎么走更方便">通勤询问</button>
              <button class="quick-chip" data-prompt="帮我重排路线，把晚上安排到江边夜景">重排行程</button>
            </div>
          </section>

          <section class="dashboard">
            <div class="main-column">
              <section class="panel card-panel">
            <div class="section-head">
              <div>
                <h3>热门城市</h3>
                <p>先挑灵感，再让 AI 帮你细化。</p>
              </div>
              <button class="ghost-btn" type="button">推荐</button>
            </div>
            <div class="tab-row" aria-hidden="true">
              <span class="tab-chip active">热门</span>
              <span class="tab-chip">海岛</span>
              <span class="tab-chip">古城</span>
              <span class="tab-chip">周末短途</span>
            </div>
            <div class="card-grid">
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条青岛海岸线一日游路线，想看海、拍照、吃海鲜，整体轻松一点。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1505765050516-f72dcac9c60d?auto=format&fit=crop&w=900&q=80" alt="海边城市" />
                  <span class="city-tag">海边</span>
                </div>
                <div class="city-body">
                  <strong>青岛海岸线与啤酒风情一日路线</strong>
                  <p>适合周末放松，拍海景、吃海鲜、傍晚散步都很顺。</p>
                  <div class="city-meta"><span>📍 青岛</span><span>10:20 更新</span></div>
                </div>
              </article>
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条适合慢游和拍照的城市漫步路线，偏建筑和街区风格，适合情侣出游。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1528164344705-47542687000d?auto=format&fit=crop&w=900&q=80" alt="欧洲古城风格街区" />
                  <span class="city-tag">建筑</span>
                </div>
                <div class="city-body">
                  <strong>适合慢游和拍照的古典街区旅行灵感</strong>
                  <p>偏向城市漫步路线，节奏舒缓，适合情侣和朋友出游。</p>
                  <div class="city-meta"><span>🏛 城市漫游</span><span>09:55 更新</span></div>
                </div>
              </article>
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条安静湖畔的小镇周末路线，节奏轻松，适合散步和拍照。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1533105079780-92b9be482077?auto=format&fit=crop&w=900&q=80" alt="湖边小镇教堂" />
                  <span class="city-tag">小镇</span>
                </div>
                <div class="city-body">
                  <strong>安静湖畔的小镇路线，适合轻松周末</strong>
                  <p>强调低强度行程和高出片率，很适合短假期补能量。</p>
                  <div class="city-meta"><span>🌿 周末游</span><span>11:05 更新</span></div>
                </div>
              </article>
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条古城漫游和小吃路线，白天逛巷子，晚上看灯光，适合第一次去。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1512453979798-5ea266f8880c?auto=format&fit=crop&w=900&q=80" alt="中式牌楼和古城街道" />
                  <span class="city-tag">古城</span>
                </div>
                <div class="city-body">
                  <strong>古城漫游与小吃路线，白天逛巷子晚上看灯光</strong>
                  <p>适合第一次去老城区的用户，路线集中、不容易走散。</p>
                  <div class="city-meta"><span>🏮 文化游</span><span>08:40 更新</span></div>
                </div>
              </article>
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条海边度假路线，想轻松一点，适合看海、拍照和发呆。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=900&q=80" alt="海滩和清澈海水" />
                  <span class="city-tag">度假</span>
                </div>
                <div class="city-body">
                  <strong>海边度假路线模板，兼顾轻松与拍照</strong>
                  <p>适合生成“少折腾、看海、出片”的高颜值路线。</p>
                  <div class="city-meta"><span>🏖 海岛游</span><span>10:48 更新</span></div>
                </div>
              </article>
              <article class="city-card quick-fill" tabindex="0" data-prompt="帮我规划一条山野休闲路线，适合短途放空，少折腾，景色要舒服。">
                <div class="city-cover">
                  <img src="https://images.unsplash.com/photo-1467269204594-9661b134dd2b?auto=format&fit=crop&w=900&q=80" alt="山间度假酒店" />
                  <span class="city-tag">山景</span>
                </div>
                <div class="city-body">
                  <strong>山野休闲路线，适合想远离喧闹的一天</strong>
                  <p>偏度假型节奏，适合亲子、情侣和短途放空场景。</p>
                  <div class="city-meta"><span>⛰ 休闲游</span><span>09:18 更新</span></div>
                </div>
              </article>
            </div>
              </section>
            </div>
"""

CHAT_APP_HTML += """
            <div class="side-column">
          <section class="panel summary-card">
            <div class="summary-banner">
              <strong id="summary-title">先告诉我一句需求，我就开始帮你拆路线。</strong>
              <span id="summary-subtitle">例如预算、城市、偏好、人数或出发地。对话越往下，我记住的信息越多，右边这些卡片也会跟着更新。</span>
            </div>

            <div class="stats">
              <div class="stat">
                <label>会话 ID</label>
                <strong id="stat-session">-</strong>
              </div>
              <div class="stat">
                <label>工具调用</label>
                <strong id="stat-tools">0</strong>
              </div>
              <div class="stat">
                <label>地图状态</label>
                <strong id="stat-map">未生成</strong>
              </div>
              <div class="stat">
                <label>路书状态</label>
                <strong id="stat-image">未生成</strong>
              </div>
            </div>

            <section class="commute-card" id="commute-card">
              <div class="commute-head">
                <strong id="commute-title">通勤结果</strong>
                <div class="commute-pill" id="commute-mode">公交 / 地铁</div>
              </div>
              <div class="commute-metrics">
                <div class="commute-metric">
                  <label>预计时长</label>
                  <strong id="commute-minutes">-</strong>
                </div>
                <div class="commute-metric">
                  <label>预计费用</label>
                  <strong id="commute-cost">-</strong>
                </div>
                <div class="commute-metric">
                  <label>路线距离</label>
                  <strong id="commute-distance">-</strong>
                </div>
              </div>
              <div class="memory-item" id="commute-detail">当你询问“从哪里到哪里怎么去”时，这里会展示结构化通勤信息。</div>
            </section>

            <div>
              <div class="section-head">
                <div>
                  <h3>已记住的信息</h3>
                  <p>AI 会逐步沉淀你的偏好。</p>
                </div>
              </div>
              <div class="memory-list" id="memory-list">
                <div class="placeholder">还没有沉淀出明确记忆。先告诉我预算、偏好、城市或人数，我会把它们整理在这里。</div>
              </div>
            </div>

            <div>
              <div class="section-head">
                <div>
                  <h3>当前路线摘要</h3>
                  <p>从最新回复里自动提取站点线索。</p>
                </div>
              </div>
              <div class="route-list" id="route-list">
                <div class="placeholder">还没有路线摘要。你可以直接说“帮我规划一条路线”，或者点左上角示例开始。</div>
              </div>
            </div>

            <div>
              <div class="section-head">
                <div>
                  <h3>快捷操作</h3>
                  <p>地图、路书和会话都在这里。</p>
                </div>
              </div>
              <div class="actions">
                <button class="action-btn" id="open-map-btn" disabled>打开动态地图</button>
                <button class="action-btn" id="open-roadbook-btn" disabled>打开路书长图</button>
              </div>
            </div>

            <div>
              <div class="section-head">
                <div>
                  <h3>路书预览</h3>
                  <p>生成后会直接显示在这里。</p>
                </div>
              </div>
              <img class="preview-image" id="roadbook-preview" alt="路书预览" />
              <div class="placeholder" id="preview-placeholder">等路书生成以后，这里会出现可直接预览的长图。</div>
            </div>

          </section>
            </div>
          </section>
        </section>

        <section class="workspace-view" id="view-packing">
          <section class="hero">
            <div class="hero-top">
              <div class="hero-copy">
                <h2>先定旅行场景，再让 AI 帮你生成行李清单。</h2>
                <p>这里先给你几个常用打包方向。点一下就会把需求带到右侧对话区，你可以继续补天气、天数、交通方式或个人习惯。</p>
              </div>
              <div class="status-pill">
                <span class="status-dot"></span>
                <span>行李助手已就绪</span>
              </div>
            </div>
            <div class="quick-row">
              <button class="quick-chip quick-fill" data-prompt="帮我生成武汉周末两天的轻装行李清单，想拍照，女生出行">周末轻装</button>
              <button class="quick-chip quick-fill" data-prompt="帮我生成夏天海边旅行的行李清单，三天两晚，情侣出行">海边度假</button>
              <button class="quick-chip quick-fill" data-prompt="帮我生成大学生穷游的极简行李清单，一天一夜，预算有限">极简穷游</button>
            </div>
          </section>

          <section class="panel card-panel">
            <div class="section-head">
              <div>
                <h3>AI 行李生成</h3>
                <p>按正常业务流程填写场景，再生成适合当前出行需求的清单请求。</p>
              </div>
            </div>
            <div class="tool-grid">
              <div class="tool-card">
                <h4>填写行李需求</h4>
                <div class="form-grid">
                  <div class="field">
                    <label for="packing-scene">出行场景</label>
                    <select id="packing-scene">
                      <option value="城市一日游">城市一日游</option>
                      <option value="周末短途">周末短途</option>
                      <option value="海边度假">海边度假</option>
                      <option value="雨天出行">雨天出行</option>
                    </select>
                  </div>
                  <div class="field">
                    <label for="packing-days">出行天数</label>
                    <select id="packing-days">
                      <option value="1天">1天</option>
                      <option value="2天1晚">2天1晚</option>
                      <option value="3天2晚">3天2晚</option>
                      <option value="4天及以上">4天及以上</option>
                    </select>
                  </div>
                  <div class="field">
                    <label for="packing-weather">天气 / 季节</label>
                    <input id="packing-weather" type="text" placeholder="例如：夏天，多雨，30 度左右" />
                  </div>
                  <div class="field">
                    <label for="packing-style">风格偏好</label>
                    <input id="packing-style" type="text" placeholder="例如：轻装、拍照、女生出行" />
                  </div>
                  <div class="field field-wide">
                    <label for="packing-notes">补充说明</label>
                    <textarea id="packing-notes" placeholder="例如：要带相机、化妆品、电脑，或者尽量控制背包重量"></textarea>
                    <div class="field-help">系统会把这些字段拼成完整需求，再送进右侧对话区，你可以继续补充或直接发送。</div>
                  </div>
                </div>
                <button class="action-btn" id="generate-packing-btn">生成行李清单需求</button>
              </div>
              <div class="tool-card">
                <h4>业务说明</h4>
                <div class="note-panel">
                  <strong>推荐补充的信息</strong>
                  <span>天数、季节、天气、交通方式、是否过夜、是否需要化妆或摄影设备，这些会让清单更像真的能拿去收拾。</span>
                </div>
                <div class="status-box" id="packing-status">
                  <strong>当前状态</strong>
                  先填写左侧表单，再点击“生成行李清单需求”。生成后会自动切回主对话区，方便继续聊。
                </div>
              </div>
            </div>
          </section>
        </section>

        <section class="workspace-view" id="view-editor">
          <section class="hero">
            <div class="hero-top">
              <div class="hero-copy">
                <h2>不必重做整条路线，直接按想法微调就行。</h2>
                <p>行程编辑器更适合“换点、删点、压缩、延后、加一顿饭”这种二次调整。点一个动作，我会帮你把修改意图带进右侧对话。</p>
              </div>
              <div class="status-pill">
                <span class="status-dot"></span>
                <span>编辑模式已就绪</span>
              </div>
            </div>
            <div class="editor-actions">
              <button class="editor-chip quick-fill" data-prompt="帮我把路线压缩一点，减少步行和来回折返">压缩路线</button>
              <button class="editor-chip quick-fill" data-prompt="帮我把晚上改成江边夜景和小吃">改晚间安排</button>
              <button class="editor-chip quick-fill" data-prompt="帮我删掉门票偏高的景点，换成免费替代点">换免费点</button>
              <button class="editor-chip quick-fill" data-prompt="帮我把最适合拍照的景点往傍晚调">调拍照时间</button>
            </div>
          </section>

          <section class="panel card-panel">
            <div class="section-head">
              <div>
                <h3>行程编辑器</h3>
                <p>基于现有路线做二次编辑，按业务流程给出修改目标，再生成编辑需求。</p>
              </div>
            </div>
            <div class="tool-grid">
              <div class="tool-card">
                <h4>填写修改目标</h4>
                <div class="form-grid">
                  <div class="field">
                    <label for="editor-type">修改类型</label>
                    <select id="editor-type">
                      <option value="替换景点">替换景点</option>
                      <option value="删除站点">删除站点</option>
                      <option value="增加餐饮点">增加餐饮点</option>
                      <option value="压缩路线">压缩路线</option>
                      <option value="调整拍照时间">调整拍照时间</option>
                    </select>
                  </div>
                  <div class="field">
                    <label for="editor-target">目标站点 / 区域</label>
                    <input id="editor-target" type="text" placeholder="例如：黄鹤楼、第一站、晚上安排" />
                  </div>
                  <div class="field field-wide">
                    <label for="editor-requirement">具体要求</label>
                    <textarea id="editor-requirement" placeholder="例如：把黄鹤楼换成凌波门，整体顺路一点；或者晚上不要商场，改成江边夜景和小吃"></textarea>
                  </div>
                </div>
                <button class="action-btn" id="generate-editor-btn">生成编辑需求</button>
              </div>
              <div class="tool-card">
                <h4>编辑提示</h4>
                <div class="composer-tip">
                  最好带上你想改的具体目标，比如“删掉哪个点”“换成什么”“为什么要改”。如果你已经生成过路线，驴蛋儿会更容易在原基础上继续改。
                </div>
                <div class="note-panel">
                  <strong>推荐说法</strong>
                  <span>“把第一站换成更适合拍照的点”、“晚上不要商场，改成江边散步”、“把总预算压到 100 元以内”。</span>
                </div>
                <div class="status-box" id="editor-status">
                  <strong>当前状态</strong>
                  先确保你已经生成过一版路线，再填写修改目标并点击“生成编辑需求”。系统会自动切回主对话区。
                </div>
              </div>
            </div>
          </section>
        </section>
      </div>
    </main>

    <aside class="assistant">
      <div class="assistant-top">
        <div class="assistant-brand">
          <div class="assistant-logo">驴</div>
          <div class="assistant-copy">
            <strong>驴蛋儿</strong>
            <span>像一个会记事、会排路线、会出地图的旅行搭子。</span>
          </div>
        </div>
        <div class="session-pill" id="session-label">会话还没开始</div>
      </div>

      <div class="chat-quick">
        <button class="chat-prompt quick-chip" data-prompt="给我规划一个适合拍照和吃饭的武汉一日游">拍照路线</button>
        <button class="chat-prompt quick-chip" data-prompt="帮我用 150 元做一条高性价比路线">预算优先</button>
        <button class="chat-prompt quick-chip" data-prompt="把白天路线改短一点，晚上安排江边夜景">继续调整</button>
      </div>

      <div class="messages" id="messages"></div>

      <div class="composer">
        <div class="composer-shell">
          <textarea id="input" placeholder="告诉我你的目的地、预算、偏好、人数或出发地点，例如：武汉一日游，预算 200，想拍照和吃本地美食"></textarea>
          <button class="send-btn" id="send-btn">发送</button>
        </div>
        <div class="hint-row">
          <span>Enter 发送，Shift + Enter 换行</span>
          <span>右侧会同步更新路线、地图和记忆</span>
        </div>
      </div>
    </aside>
  </div>

  <script>
    const STORAGE_KEYS = {
      sessionId: "lvdaner_session_id",
      authUser: "lvdaner_auth_user",
    };

    const state = {
      sessionId: localStorage.getItem(STORAGE_KEYS.sessionId) || "",
      mapUrl: "",
      roadbookUrl: "",
      toolsUsed: [],
      lastReply: "",
      loading: false,
      memory: {},
      replyKind: "chat",
      user: null,
      bootstrapped: false,
    };

    const messagesEl = document.getElementById("messages");
    const inputEl = document.getElementById("input");
    const sendBtn = document.getElementById("send-btn");
    const loginOverlayEl = document.getElementById("login-overlay");
    const loginFormEl = document.getElementById("login-form");
    const loginUsernameEl = document.getElementById("login-username");
    const loginPasswordEl = document.getElementById("login-password");
    const loginErrorEl = document.getElementById("login-error");
    const loginSubmitEl = document.getElementById("login-submit");
    const modePillEl = document.getElementById("mode-pill");
    const userChipEl = document.getElementById("user-chip");
    const logoutBtnEl = document.getElementById("logout-btn");
    const sessionLabelEl = document.getElementById("session-label");
    const summaryTitleEl = document.getElementById("summary-title");
    const summarySubtitleEl = document.getElementById("summary-subtitle");
    const memoryListEl = document.getElementById("memory-list");
    const routeListEl = document.getElementById("route-list");
    const openMapBtn = document.getElementById("open-map-btn");
    const openRoadbookBtn = document.getElementById("open-roadbook-btn");
    const roadbookPreview = document.getElementById("roadbook-preview");
    const previewPlaceholder = document.getElementById("preview-placeholder");
    const commuteCardEl = document.getElementById("commute-card");
    const commuteTitleEl = document.getElementById("commute-title");
    const commuteModeEl = document.getElementById("commute-mode");
    const commuteMinutesEl = document.getElementById("commute-minutes");
    const commuteCostEl = document.getElementById("commute-cost");
    const commuteDistanceEl = document.getElementById("commute-distance");
    const commuteDetailEl = document.getElementById("commute-detail");
    const statSessionEl = document.getElementById("stat-session");
    const statToolsEl = document.getElementById("stat-tools");
    const statMapEl = document.getElementById("stat-map");
    const statImageEl = document.getElementById("stat-image");
    const packingSceneEl = document.getElementById("packing-scene");
    const packingDaysEl = document.getElementById("packing-days");
    const packingWeatherEl = document.getElementById("packing-weather");
    const packingStyleEl = document.getElementById("packing-style");
    const packingNotesEl = document.getElementById("packing-notes");
    const packingStatusEl = document.getElementById("packing-status");
    const generatePackingBtn = document.getElementById("generate-packing-btn");
    const editorTypeEl = document.getElementById("editor-type");
    const editorTargetEl = document.getElementById("editor-target");
    const editorRequirementEl = document.getElementById("editor-requirement");
    const editorStatusEl = document.getElementById("editor-status");
    const generateEditorBtn = document.getElementById("generate-editor-btn");
    const navItems = Array.from(document.querySelectorAll(".nav-item[data-view]"));
    const workspaceViews = Array.from(document.querySelectorAll(".workspace-view"));
"""

CHAT_APP_HTML += """
    function escapeHtml(text) {
      return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    }

    function nowLabel() {
      const now = new Date();
      return now.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
    }

    function persistSessionId() {
      if (state.sessionId) {
        localStorage.setItem(STORAGE_KEYS.sessionId, state.sessionId);
      } else {
        localStorage.removeItem(STORAGE_KEYS.sessionId);
      }
    }

    function getStoredUser() {
      const raw = localStorage.getItem(STORAGE_KEYS.authUser);
      if (!raw) return null;
      try {
        return JSON.parse(raw);
      } catch (error) {
        localStorage.removeItem(STORAGE_KEYS.authUser);
        return null;
      }
    }

    function setStoredUser(user) {
      if (user) {
        localStorage.setItem(STORAGE_KEYS.authUser, JSON.stringify(user));
      } else {
        localStorage.removeItem(STORAGE_KEYS.authUser);
      }
    }

    function resetWorkspaceState() {
      state.sessionId = "";
      state.mapUrl = "";
      state.roadbookUrl = "";
      state.toolsUsed = [];
      state.lastReply = "";
      state.loading = false;
      state.memory = {};
      state.replyKind = "chat";
      persistSessionId();
    }

    function renderAuthState() {
      const loggedIn = Boolean(state.user);
      loginOverlayEl.classList.toggle("hidden", loggedIn);
      if (logoutBtnEl) logoutBtnEl.disabled = !loggedIn;
      if (sendBtn) sendBtn.disabled = !loggedIn || state.loading;

      const displayName = loggedIn
        ? (state.user.display_name || state.user.username || "WK")
        : "访客";
      if (userChipEl) {
        userChipEl.textContent = String(displayName).slice(0, 2).toUpperCase();
        userChipEl.title = loggedIn ? `当前用户：${displayName}` : "未登录";
      }

      if (!loggedIn) {
        modePillEl.textContent = "请先登录后使用";
      }
    }

    function addMessage(role, text, extra = {}) {
      const row = document.createElement("div");
      row.className = `message-row ${role === "user" ? "user" : "bot"}`;
      const avatar = role === "user" ? "我" : "驴";
      const name = role === "user" ? "你" : "驴蛋儿";
      row.innerHTML = `
        ${role === "user" ? "" : `<div class="avatar bot">${avatar}</div>`}
        <div class="bubble-wrap">
          <div class="meta">${name} · ${extra.time || nowLabel()}</div>
          <div class="bubble">${escapeHtml(text)}</div>
        </div>
        ${role === "user" ? `<div class="avatar user">${avatar}</div>` : ""}
      `;
      messagesEl.appendChild(row);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      return row;
    }

    function addTyping() {
      const row = document.createElement("div");
      row.className = "message-row";
      row.id = "typing-row";
      row.innerHTML = `
        <div class="avatar bot">驴</div>
        <div class="bubble-wrap">
          <div class="meta">驴蛋儿 · 正在思考</div>
          <div class="bubble">
            <span class="typing"><span></span><span></span><span></span></span>
          </div>
        </div>
      `;
      messagesEl.appendChild(row);
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function removeTyping() {
      const row = document.getElementById("typing-row");
      if (row) row.remove();
    }

    function extractRouteLines(text) {
      const lines = text.split("\\n").map(line => line.trim()).filter(Boolean);
      const bullets = lines.filter(line =>
        line.startsWith("- ") ||
        /^\\d+[.、]/.test(line) ||
        /\\d{1,2}:\\d{2}/.test(line)
      );
      return bullets.slice(0, 6);
    }

    function renderRouteSummary(reply) {
      const items = extractRouteLines(reply);
      if (!items.length) {
        routeListEl.innerHTML = `<div class="placeholder">这次回复里还没有明确的站点列表。通常你说“帮我规划路线”之后，这里就会自动生成摘要。</div>`;
        return;
      }
      routeListEl.innerHTML = items.map((item, index) => `
        <div class="route-item">
          <div class="route-index">${index + 1}</div>
          <div class="route-copy">
            <strong>${escapeHtml(item.replace(/^-\\s*/, "").replace(/^\\d+[.、]\\s*/, ""))}</strong>
            <span>${index === 0 ? "从这里开始看，后续可以继续要求它压缩、延长或替换站点。" : "这条摘要来自最近一次回复里的路线信息提取。"}</span>
          </div>
        </div>
      `).join("");
    }

    function renderMemory(memory = {}) {
      const entries = [];
      if (memory.city) entries.push(["城市", memory.city]);
      if (memory.budget) entries.push(["预算", `${memory.budget} 元`]);
      if (Array.isArray(memory.interests) && memory.interests.length) entries.push(["偏好", memory.interests.join("、")]);
      if (memory.group_size) entries.push(["人数", `${memory.group_size} 人`]);
      if (memory.prefer_free) entries.push(["倾向", "尽量免费或高性价比"]);
      if (memory.turn_count) entries.push(["已聊轮次", `${memory.turn_count} 轮`]);
      if (memory.ready_to_plan) entries.push(["规划状态", "已具备开始规划条件"]);

      if (!entries.length) {
        memoryListEl.innerHTML = `<div class="placeholder">还没有沉淀出明确记忆。你先告诉我预算、偏好、城市或人数，我会把它们记在这里。</div>`;
        return;
      }

      memoryListEl.innerHTML = entries.map(([label, value]) => `
        <div class="memory-item"><strong>${escapeHtml(label)}：</strong>${escapeHtml(value)}</div>
      `).join("");
    }

    function summarizeReply(data) {
      const kind = data.reply_kind || "chat";
      if (kind === "packing") {
        summaryTitleEl.textContent = "这次生成的是行李清单，不是路线规划。";
        summarySubtitleEl.textContent = "你可以继续补季节、天气、过夜天数、是否需要相机或化妆品，我会把清单再细化。";
      } else if (kind === "plan") {
        summaryTitleEl.textContent = "路线规划已开始成形，可以继续细化时间、预算和站点。";
        summarySubtitleEl.textContent = "如果地图或路书已经生成，你可以直接用下面的按钮打开；也可以继续说“换一个景点”或“压缩路线”。";
      } else if (kind === "commute") {
        summaryTitleEl.textContent = "这次更像通勤问答，我把通行信息单独提到了上面。";
        summarySubtitleEl.textContent = "你可以继续补充终点、交通方式偏好或时间要求，我会继续往下接。";
      } else if (kind === "greeting") {
        summaryTitleEl.textContent = "先简单说需求就行，我会从对话里自己抽取关键信息。";
        summarySubtitleEl.textContent = "例如“武汉一日游，预算 200，想拍照和吃饭”，不用按表单填写。";
      } else {
        summaryTitleEl.textContent = "对话已更新，右侧卡片会继续跟着你的需求变化。";
        summarySubtitleEl.textContent = "如果你准备开始正式排路线，直接说预算、偏好、城市和出发点就可以。";
      }
    }

    function inferCommuteDetails(reply) {
      const text = reply || "";
      const durationMatch = text.match(/(\\d+(?:\\.\\d+)?\\s*(?:分钟|小时))/);
      const costMatch = text.match(/(\\d+(?:\\.\\d+)?\\s*元)/);
      const distanceMatch = text.match(/(\\d+(?:\\.\\d+)?\\s*(?:公里|km|KM))/);
      commuteMinutesEl.textContent = durationMatch ? durationMatch[1] : "-";
      commuteCostEl.textContent = costMatch ? costMatch[1] : "-";
      commuteDistanceEl.textContent = distanceMatch ? distanceMatch[1] : "-";
      commuteDetailEl.textContent = text || "当前没有可展示的通勤详情。";
    }

    function updateSidePanel(data) {
      state.sessionId = data.session_id || state.sessionId;
      state.mapUrl = data.map_live_url || "";
      state.roadbookUrl = data.roadbook_image ? fileUrlFromPath(data.roadbook_image) : "";
      state.toolsUsed = Array.isArray(data.tools_used) ? data.tools_used : [];
      state.lastReply = data.reply || "";
      state.memory = data.memory || state.memory || {};
      state.replyKind = data.reply_kind || "chat";

      persistSessionId();

      sessionLabelEl.textContent = state.sessionId ? `当前会话：${state.sessionId}` : "会话还没开始";
      openMapBtn.disabled = !state.mapUrl;
      openRoadbookBtn.disabled = !state.roadbookUrl;
      updateSessionStats();

      renderMemory(state.memory);
      renderRouteSummary(state.lastReply);
      summarizeReply(data);

      if (state.replyKind === "commute") {
        commuteCardEl.classList.add("visible");
        commuteTitleEl.textContent = "通勤结果";
        commuteModeEl.textContent = state.toolsUsed.includes("estimate_commute") ? "智能估算" : "通勤问答";
        inferCommuteDetails(state.lastReply);
      } else {
        commuteCardEl.classList.remove("visible");
      }

      if (state.roadbookUrl) {
        roadbookPreview.src = state.roadbookUrl;
        roadbookPreview.style.display = "block";
        previewPlaceholder.style.display = "none";
      } else {
        roadbookPreview.removeAttribute("src");
        roadbookPreview.style.display = "none";
        previewPlaceholder.style.display = "grid";
      }
    }

    function fileUrlFromPath(path) {
      if (!path) return "";
      const normalized = path.replace(/\\\\/g, "/");
      const filename = normalized.split("/").pop();
      return filename ? `/api/v1/roadbook/${encodeURIComponent(filename)}` : "";
    }

    async function checkHealth() {
      try {
        const response = await fetch("/health");
        const data = await response.json();
        modePillEl.textContent = data.has_llm ? "大模型已连接" : "当前为本地简化模式";
      } catch (error) {
        modePillEl.textContent = "服务状态未确认";
      }
    }

    function updateSessionStats() {
      sessionLabelEl.textContent = state.sessionId ? `当前会话：${state.sessionId}` : "会话还没开始";
      if (statSessionEl) statSessionEl.textContent = state.sessionId || "-";
      if (statToolsEl) statToolsEl.textContent = String((state.toolsUsed || []).length);
      if (statMapEl) statMapEl.textContent = state.mapUrl ? "已生成" : "未生成";
      if (statImageEl) statImageEl.textContent = state.roadbookUrl ? "已生成" : "未生成";
    }

    function renderWorkspaceDefaults() {
      renderMemory(state.memory || {});
      renderRouteSummary(state.lastReply || "");
      switchWorkspace("planner");
      updateSessionStats();
      openMapBtn.disabled = !state.mapUrl;
      openRoadbookBtn.disabled = !state.roadbookUrl;
      if (!state.roadbookUrl) {
        roadbookPreview.removeAttribute("src");
        roadbookPreview.style.display = "none";
        previewPlaceholder.style.display = "grid";
      }
      if (state.replyKind !== "commute") {
        commuteCardEl.classList.remove("visible");
      }
    }

    function bootstrapApp(force = false) {
      if (state.bootstrapped && !force) return;
      state.bootstrapped = true;
      renderWorkspaceDefaults();
      if (!messagesEl.childElementCount) {
        addMessage("bot", "来吧，像聊天一样告诉我你的旅行需求。比如“武汉一日游，预算 200，想拍照和吃本地美食”，我会一边记，一边帮你排路线。", { time: "刚刚" });
      }
      checkHealth();
      inputEl.focus();
    }

    async function handleLogin(event) {
      event.preventDefault();
      if (state.loading) return;

      const username = loginUsernameEl.value.trim();
      const password = loginPasswordEl.value;
      if (!username || !password) {
        loginErrorEl.textContent = "请输入账号和密码";
        return;
      }

      loginErrorEl.textContent = "";
      loginSubmitEl.disabled = true;
      loginSubmitEl.textContent = "登录中...";

      try {
        const response = await fetch("/api/v1/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, password }),
        });
        const data = await response.json();

        if (!response.ok) {
          loginErrorEl.textContent = data.detail || "账号或密码错误";
          return;
        }

        state.user = data;
        state.bootstrapped = false;
        setStoredUser(data);
        renderAuthState();
        loginPasswordEl.value = "";
        bootstrapApp(true);
      } catch (error) {
        loginErrorEl.textContent = "登录失败，请确认服务已经启动";
      } finally {
        loginSubmitEl.disabled = false;
        loginSubmitEl.textContent = "登录进入";
      }
    }

    function logout() {
      resetWorkspaceState();
      state.user = null;
      state.bootstrapped = false;
      setStoredUser(null);
      messagesEl.innerHTML = "";
      renderWorkspaceDefaults();
      renderAuthState();
      loginErrorEl.textContent = "";
      loginPasswordEl.value = "";
      loginOverlayEl.classList.remove("hidden");
      loginUsernameEl.focus();
    }

    function initializeApp() {
      state.user = getStoredUser();
      renderWorkspaceDefaults();
      renderAuthState();

      if (state.user) {
        if (loginUsernameEl && state.user.username) {
          loginUsernameEl.value = state.user.username;
        }
        bootstrapApp(true);
        return;
      }

      resetWorkspaceState();
      messagesEl.innerHTML = "";
      renderWorkspaceDefaults();
      loginUsernameEl.value = loginUsernameEl.value || "admin";
      loginPasswordEl.value = loginPasswordEl.value || "123456";
      loginUsernameEl.focus();
    }

    async function sendMessage(message) {
      if (!state.user) {
        renderAuthState();
        loginUsernameEl.focus();
        return;
      }
      if (!message.trim() || state.loading) return;
      state.loading = true;
      sendBtn.disabled = true;
      sendBtn.textContent = "发送中";

      addMessage("user", message);
      addTyping();

      try {
        const response = await fetch("/api/v1/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message,
            session_id: state.sessionId || null,
          }),
        });

        const data = await response.json();
        removeTyping();

        if (!response.ok) {
          addMessage("bot", data.detail || "请求失败了，我这边没有拿到正常结果。");
          return;
        }

        addMessage("bot", data.reply || "这次没有拿到可展示的回复。");
        updateSidePanel(data);
      } catch (error) {
        removeTyping();
        addMessage("bot", "网络请求没有成功，你可以再试一次。");
      } finally {
        state.loading = false;
        sendBtn.disabled = false;
        sendBtn.textContent = "发送";
        inputEl.focus();
      }
    }

    function switchWorkspace(viewName) {
      navItems.forEach(item => {
        item.classList.toggle("active", item.dataset.view === viewName);
      });
      workspaceViews.forEach(view => {
        view.classList.toggle("active", view.id === `view-${viewName}`);
      });
    }

    function fillComposer(prompt) {
      if (!prompt) return;
      inputEl.value = prompt;
      inputEl.focus();
    }

    function setStatusBox(element, title, message) {
      if (!element) return;
      element.innerHTML = `<strong>${escapeHtml(title)}</strong>${escapeHtml(message)}`;
    }

    function buildPackingPrompt() {
      const scene = packingSceneEl.value.trim();
      const days = packingDaysEl.value.trim();
      const weather = packingWeatherEl.value.trim();
      const style = packingStyleEl.value.trim();
      const notes = packingNotesEl.value.trim();

      if (!scene || !days) {
        setStatusBox(packingStatusEl, "信息不完整", "请至少选择出行场景和天数。");
        return "";
      }

      const parts = [
        `帮我生成一份${scene}的行李清单`,
        `时长是${days}`,
      ];
      if (weather) parts.push(`天气/季节是${weather}`);
      if (style) parts.push(`风格偏好是${style}`);
      if (notes) parts.push(`补充要求：${notes}`);

      setStatusBox(packingStatusEl, "已生成需求", "内容已经带入右侧输入框，你可以直接发送，或者再补一句个人习惯。");
      return parts.join("，") + "。";
    }

    function buildEditorPrompt() {
      const type = editorTypeEl.value.trim();
      const target = editorTargetEl.value.trim();
      const requirement = editorRequirementEl.value.trim();

      if (!requirement) {
        setStatusBox(editorStatusEl, "信息不完整", "请至少写清楚这次你想怎么改。");
        return "";
      }

      const parts = [`帮我${type}`];
      if (target) parts.push(`目标是${target}`);
      parts.push(`具体要求：${requirement}`);

      setStatusBox(editorStatusEl, "已生成需求", "修改需求已经带入右侧输入框。若你之前已经生成过路线，现在可以直接发送继续调整。");
      return parts.join("，") + "。";
    }

    inputEl.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        const message = inputEl.value;
        inputEl.value = "";
        sendMessage(message);
      }
    });

    sendBtn.addEventListener("click", () => {
      const message = inputEl.value;
      inputEl.value = "";
      sendMessage(message);
    });

    if (generatePackingBtn) {
      generatePackingBtn.addEventListener("click", () => {
        const prompt = buildPackingPrompt();
        if (!prompt) return;
        switchWorkspace("planner");
        fillComposer(prompt);
      });
    }

    if (generateEditorBtn) {
      generateEditorBtn.addEventListener("click", () => {
        const prompt = buildEditorPrompt();
        if (!prompt) return;
        switchWorkspace("planner");
        fillComposer(prompt);
      });
    }

    navItems.forEach(item => {
      item.addEventListener("click", () => {
        switchWorkspace(item.dataset.view);
      });
    });

    document.querySelectorAll(".quick-chip").forEach(button => {
      button.addEventListener("click", () => {
        fillComposer(button.dataset.prompt || "");
      });
    });

    document.querySelectorAll(".quick-fill").forEach(button => {
      const applyPrompt = () => {
        switchWorkspace("planner");
        fillComposer(button.dataset.prompt || "");
      };
      button.addEventListener("click", applyPrompt);
      if (button.classList.contains("city-card")) {
        button.addEventListener("keydown", event => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            applyPrompt();
          }
        });
      }
    });

    openMapBtn.addEventListener("click", () => {
      if (state.mapUrl) window.open(state.mapUrl, "_blank", "noopener");
    });

    openRoadbookBtn.addEventListener("click", () => {
      if (state.roadbookUrl) window.open(state.roadbookUrl, "_blank", "noopener");
    });
    if (loginFormEl) {
      loginFormEl.addEventListener("submit", handleLogin);
    }

    if (logoutBtnEl) {
      logoutBtnEl.addEventListener("click", logout);
    }

    initializeApp();
  </script>
</body>
</html>
"""
