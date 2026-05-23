/* ===== API 基础地址 ===== */
const API_BASE = '/api/v1';

/* ===== 通用 API 调用 ===== */
async function apiCall(method, path, body) {
    const opts = {
        method,
        headers: { 'Content-Type': 'application/json' },
    };
    if (body) opts.body = JSON.stringify(body);
    const resp = await fetch(`${API_BASE}${path}`, opts);
    if (!resp.ok) {
        const detail = await resp.text();
        throw new Error(`HTTP ${resp.status}: ${detail}`);
    }
    return resp.json();
}

/* ===== Tab 切换 ===== */
document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    });
});

/* ===== 健康检查 ===== */
async function checkHealth() {
    const indicator = document.getElementById('health-indicator');
    try {
        const data = await apiCall('GET', '/health');
        indicator.textContent = '服务正常';
        indicator.className = 'health ok';
    } catch {
        indicator.textContent = '服务异常';
        indicator.className = 'health error';
    }
}
checkHealth();

/* ===== 工具：渲染错误表格 ===== */
function renderErrors(errors, tbodyId, noDataId) {
    const tbody = document.getElementById(tbodyId);
    const noData = document.getElementById(noDataId);
    tbody.innerHTML = '';

    if (!errors || errors.length === 0) {
        noData.style.display = 'block';
        return;
    }
    noData.style.display = 'none';

    errors.forEach(e => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><span class="badge ${e.severity}">${severityLabel(e.severity)}</span></td>
            <td>${categoryLabel(e.category)}</td>
            <td>${escapeHtml(e.location)}</td>
            <td>${escapeHtml(e.original_text)}</td>
            <td>${escapeHtml(e.suggested_fix)}</td>
            <td>${e.status || 'new'}</td>
        `;
        tbody.appendChild(tr);
    });
}

function severityLabel(s) {
    const map = { critical: '严重', major: '主要', minor: '次要' };
    return map[s] || s;
}

function categoryLabel(c) {
    const map = {
        typo: '错别字', grammar: '语法', punctuation: '标点',
        sensitive: '敏感信息', logic: '逻辑序号',
        reference: '参考文献', terminology: '术语', legal_citation: '法规引文',
        fact: '事实', cross_chapter: '前后矛盾', knowledge: '知识性',
    };
    return map[c] || c;
}

function escapeHtml(text) {
    if (!text) return '';
    const d = document.createElement('div');
    d.textContent = text;
    return d.innerHTML;
}

/* ===== 工具：渲染质量报告 ===== */
function renderQualityReport(report, containerId, pass) {
    const el = document.getElementById(containerId);
    if (!report) {
        el.style.display = 'none';
        return;
    }
    el.style.display = 'block';
    el.textContent = report;
    el.className = 'report-card ' + (pass ? 'pass' : 'fail');
}

/* ===== 工具：设置状态 ===== */
function setStatus(statusId, text, cls) {
    const el = document.getElementById(statusId);
    el.textContent = text;
    el.className = 'status-bar ' + cls;
}

/* ===== 工具：切换结果区域 ===== */
function showResult(resultId, show) {
    document.getElementById(resultId).style.display = show ? 'block' : 'none';
}

/* ================================================================ */
/*  审校                                                             */
/* ================================================================ */
async function startReview() {
    const content = document.getElementById('content').value.trim();
    if (!content) {
        setStatus('review-status', '请输入稿件内容', 'error');
        return;
    }

    const btn = document.getElementById('btn-review');
    btn.disabled = true;
    showResult('review-result', false);
    setStatus('review-status', '正在审校中，请稍候...', 'loading');

    try {
        const data = await apiCall('POST', '/review', {
            content,
            check_level: document.getElementById('check-level').value,
            max_rounds: parseInt(document.getElementById('max-rounds').value),
            user_id: 'default_user',
        });

        const pass = data.pass_quality && data.task_completed;
        renderQualityReport(data.quality_report, 'quality-report', pass);
        renderErrors(data.errors, 'errors-body', 'no-errors');
        showResult('review-result', true);

        const total = data.errors ? data.errors.length : 0;
        setStatus('review-status',
            `审校完成 — 共 ${total} 个错误 | 校次: ${data.current_round} | 质量: ${pass ? '通过' : '未通过'}`,
            pass ? 'success' : 'error');
    } catch (err) {
        setStatus('review-status', `请求失败: ${err.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
}

/* ================================================================ */
/*  检索                                                             */
/* ================================================================ */
async function startRetrieve() {
    const query = document.getElementById('query').value.trim();
    if (!query) {
        setStatus('retrieve-status', '请输入查询内容', 'error');
        return;
    }

    const btn = document.getElementById('btn-retrieve');
    btn.disabled = true;
    showResult('retrieve-result', false);
    setStatus('retrieve-status', '正在检索中，请稍候...', 'loading');

    try {
        const data = await apiCall('POST', '/retrieve', {
            query,
            user_id: 'default_user',
            source: 'auto',
        });

        document.getElementById('retrieve-answer').textContent = data.answer || '(无返回结果)';
        showResult('retrieve-result', true);
        setStatus('retrieve-status', '检索完成', 'success');
    } catch (err) {
        setStatus('retrieve-status', `检索失败: ${err.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
}

/* ================================================================ */
/*  恢复会话                                                          */
/* ================================================================ */
async function resumeSession() {
    const threadId = document.getElementById('thread-id').value.trim();
    if (!threadId) {
        setStatus('resume-status', '请输入会话 ID', 'error');
        return;
    }

    const btn = document.getElementById('btn-resume');
    btn.disabled = true;
    showResult('resume-result', false);
    setStatus('resume-status', '正在恢复会话...', 'loading');

    try {
        const data = await apiCall('POST', '/resume', { thread_id: threadId });

        const pass = data.pass_quality && data.task_completed;
        renderQualityReport(data.quality_report, 'resume-quality-report', pass);
        renderErrors(data.errors, 'resume-errors-body', 'resume-no-errors');
        showResult('resume-result', true);

        const total = data.errors ? data.errors.length : 0;
        setStatus('resume-status',
            `会话已恢复 — 共 ${total} 个错误 | 校次: ${data.current_round}`,
            'success');
    } catch (err) {
        setStatus('resume-status', `恢复失败: ${err.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
}

/* ===== 回车快捷键：审校文本域 Ctrl+Enter 提交 ===== */
document.getElementById('content').addEventListener('keydown', e => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        startReview();
    }
});
