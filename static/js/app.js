/**
 * 简历优化工具 v3.0 — 前端全部交互
 */

const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const fileNameEl = document.getElementById('fileName');
const optimizeBtn = document.getElementById('optimizeBtn');
const loading = document.getElementById('loading');
const loadingText = document.getElementById('loadingText');
const resultContainer = document.getElementById('resultContainer');

let resultData = null;

// ── 上传 ──
uploadZone.addEventListener('click', () => fileInput.click());
uploadZone.addEventListener('dragover', e => { e.preventDefault(); uploadZone.classList.add('drag-over'); });
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'));
uploadZone.addEventListener('drop', e => {
  e.preventDefault();
  uploadZone.classList.remove('drag-over');
  if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', e => {
  if (e.target.files.length) handleFile(e.target.files[0]);
});
function handleFile(file) {
  const valid = ['.pdf', '.docx', '.txt', '.md'];
  if (!valid.includes('.' + file.name.split('.').pop().toLowerCase())) {
    showToast('仅支持 PDF / Word / TXT', 'error');
    return;
  }
  fileNameEl.textContent = `✅ ${file.name}`;
  fileNameEl.style.display = 'flex';
}

// ── Tab ──
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById(tab.dataset.tab).classList.add('active');
  });
});

// ── Loading ──
const msgs = ['🔍 正在解析简历...','📊 AI分析匹配度...','✍️ 优化简历措辞...','✅ 生成修改建议...','📥 准备结果...'];
let msgIdx = 0, msgTimer = null;
function startLoading() {
  msgIdx = 0;
  loadingText.textContent = msgs[0];
  loading.classList.add('active');
  msgTimer = setInterval(() => { msgIdx = (msgIdx + 1) % msgs.length; loadingText.textContent = msgs[msgIdx]; }, 1800);
}
function stopLoading() { clearInterval(msgTimer); loading.classList.remove('active'); }

// ── 主流程 ──
optimizeBtn.addEventListener('click', async () => {
  const jd = document.getElementById('jdText').value.trim();
  const file = fileInput.files[0];
  const text = document.getElementById('resumeText').value.trim();
  if (!jd) { showToast('请输入职位描述', 'error'); return; }
  if (!file && !text) { showToast('请上传简历或粘贴文本', 'error'); return; }

  const form = new FormData();
  if (file) form.append('resume', file);
  if (text) form.append('resume_text', text);
  form.append('job_description', jd);

  startLoading();
  optimizeBtn.disabled = true;

  const token = localStorage.getItem('token');
  const url = token ? '/api/optimize-pro' : '/api/optimize';

  try {
    const opts = { method: 'POST', body: form };
    if (token) opts.headers = { 'Authorization': `Bearer ${token}` };

    const res = await fetch(url, opts);
    if (res.status === 429) {
      showToast('今日额度已用完，请升级Pro套餐', 'error');
      setTimeout(() => { window.location.href = '/pricing'; }, 1500);
      return;
    }
    if (res.status === 401) {
      showToast('请先登录', 'error');
      return;
    }
    if (!res.ok) { const d = await res.json(); throw new Error(d.detail || '失败'); }

    const json = await res.json();
    resultData = json.data;
    renderResult(json);

    // 更新用户信息
    if (json.user) {
      localStorage.setItem('user', JSON.stringify(json.user));
      updateUserUI();
    }
  } catch (e) {
    showToast(e.message, 'error');
  } finally {
    stopLoading();
    optimizeBtn.disabled = false;
  }
});

// ── 渲染 ──
function renderResult(json) {
  const d = json.data;
  const meta = json.meta;
  const scores = json.scores;

  // 总评分
  const score = scores ? scores.total : d.match_score;
  const level = scores ? scores.level : {name:'匹配度',color:'#7c3aed',desc:''};
  document.getElementById('scoreNum').textContent = score;
  document.getElementById('scoreNum').style.background = level.color;
  document.getElementById('scoreMeter').style.width = score + '%';
  document.getElementById('scoreLevel').innerHTML =
    `<div class="score-level" style="background:${level.color};">${level.name} — ${level.desc}</div>`;

  // 评分明细
  if (scores && scores.breakdown) {
    let html = '';
    const colors = ['#7c3aed','#059669','#2563eb','#d97706','#dc2626','#0891b2'];
    let ci = 0;
    for (const [key, dim] of Object.entries(scores.breakdown)) {
      const pct = Math.round(dim.score / dim.max * 100);
      html += `<div class="score-dim">
        <div style="font-weight:600;font-size:13px;">${dim.label}</div>
        <div style="font-size:22px;font-weight:700;color:${colors[ci % colors.length]};">${dim.score}<span style="font-size:12px;color:var(--gray-400);">/${dim.max}</span></div>
        <div class="dim-bar"><div class="dim-fill" style="width:${pct}%;background:${colors[ci % colors.length]};"></div></div>
      </div>`;
      ci++;
    }
    document.getElementById('scoreBreakdown').innerHTML = html;
    setTimeout(() => {
      document.querySelectorAll('.dim-fill').forEach(el => el.style.width = el.style.width);
    }, 100);
  }

  // 优势/差距
  document.getElementById('strengths').innerHTML = (d.strengths||[]).map(s => `<span class="tag tag-green">${esc(s)}</span>`).join('');
  document.getElementById('gaps').innerHTML = (d.gaps||[]).map(g => `<span class="tag tag-red">${esc(g)}</span>`).join('');

  // 优化后简历
  const r = d.optimized_resume;
  let resumeHTML = `<div class="resume-name">${esc(r.name||'')}</div>
    <div class="resume-summary">${esc(r.summary||'')}</div>
    <div class="resume-section-title">核心技能</div>
    <div class="resume-skills">${(r.skills||[]).map(s => `• ${esc(s)}`).join('<br>')}</div>
    <div class="resume-section-title">工作经历</div>`;

  (r.experience||[]).forEach(exp => {
    resumeHTML += `<div class="resume-exp-item">
      <div class="resume-exp-header"><span class="resume-exp-company">${esc(exp.company||'')}</span><span class="resume-exp-duration">${esc(exp.duration||'')}</span></div>
      <div class="resume-exp-title">${esc(exp.title||'')}</div>
      <ul class="resume-exp-bullets">${(exp.bullets||[]).map(b => `<li>${esc(b)}</li>`).join('')}</ul></div>`;
  });

  resumeHTML += `<div class="resume-section-title">教育背景</div>`;
  (r.education||[]).forEach(edu => {
    resumeHTML += `<div style="margin-bottom:4px"><strong>${esc(edu.school||'')}</strong> — ${esc(edu.degree||'')} (${esc(edu.year||'')})</div>`;
  });
  if (r.other && r.other.length) {
    resumeHTML += `<div class="resume-section-title">其他</div>${r.other.map(o => `• ${esc(o)}`).join('<br>')}`;
  }
  document.getElementById('optimizedResume').innerHTML = resumeHTML;

  // 建议
  document.getElementById('suggestions').innerHTML = (d.suggestions||[]).map(s => `
    <div class="suggestion-card">
      <div class="section-badge">${esc(s.section||'')}</div>
      <div class="issue">❌ ${esc(s.issue||'')}</div>
      <div class="fix">💡 ${esc(s.suggestion||'')}</div>
      <div class="example"><strong>示例：</strong>${esc(s.example||'')}</div>
    </div>`).join('');

  document.getElementById('tokenInfo').textContent =
    `本次: ${meta.input_tokens} 输入 + ${meta.output_tokens} 输出 | 费用 ¥${meta.cost_yuan} | ${meta.model}`;

  resultContainer.classList.add('active');
  resultContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ── 复制 ──
document.getElementById('copyBtn').addEventListener('click', () => {
  const t = document.getElementById('optimizedResume').innerText;
  navigator.clipboard.writeText(t).then(() => showToast('✅ 已复制','success')).catch(() => showToast('复制失败','error'));
});

// ── 下载 Word (服务端生成真正 docx) ──
document.getElementById('downloadWordBtn').addEventListener('click', async () => {
  if (!resultData) return;
  try {
    const form = new FormData();
    form.append('result_data', JSON.stringify(resultData));
    const res = await fetch('/api/export-docx', { method: 'POST', body: form });
    if (!res.ok) throw new Error('导出失败');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = '优化后的简历.docx';
    a.click();
    URL.revokeObjectURL(url);
    showToast('✅ Word 下载完成', 'success');
  } catch (e) {
    showToast('导出失败: ' + e.message, 'error');
  }
});

// ── 重新开始 ──
document.getElementById('newBtn').addEventListener('click', () => {
  resultContainer.classList.remove('active');
  resultData = null;
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

// ── 工具函数 ──
function esc(str) {
  if (!str) return '';
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}
function showToast(msg, type) {
  const t = document.createElement('div');
  t.className = `toast toast-${type}`;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 3000);
}

// ── 全局暴露 updateUserUI ──
function updateUserUI() {
  const token = localStorage.getItem('token');
  const user = JSON.parse(localStorage.getItem('user') || 'null');
  if (token && user) {
    const loggedIn = document.getElementById('userMenuLoggedIn');
    const guest = document.getElementById('userMenuGuest');
    if (loggedIn) loggedIn.classList.add('active');
    if (guest) guest.style.display = 'none';
    const avatar = document.getElementById('userAvatar');
    if (avatar) avatar.textContent = (user.username||'U')[0].toUpperCase();
    const nameDisplay = document.getElementById('userNameDisplay');
    if (nameDisplay) nameDisplay.textContent = user.username;
    const left = user.daily_quota_left ?? 0;
    const total = user.daily_quota_total ?? 2;
    const badge = document.getElementById('quotaBadge');
    if (badge) {
      badge.textContent = `${left}/${total} 次`;
      badge.className = 'quota-bar ' + (left > 0 ? 'ok' : 'zero');
    }
  } else {
    const loggedIn = document.getElementById('userMenuLoggedIn');
    const guest = document.getElementById('userMenuGuest');
    if (loggedIn) loggedIn.classList.remove('active');
    if (guest) guest.style.display = 'flex';
  }
}
