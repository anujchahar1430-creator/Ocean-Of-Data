/**
 * OCEAN OF DATA — Main Application v2
 * Full dashboard: search, selection, comparison, charts, tutorial,
 * correlation, export (PNG/CSV), trend lines, toast notifications.
 */
import { Chart, registerables } from 'chart.js';
import { api } from './api.js';

Chart.register(...registerables);

// ── State ────────────────────────────────────────────────
const state = {
    selectedIndicators: [],
    selectedEntities: [],
    chartInstance: null,
    chartType: 'line',
    lastData: null,
    showTrend: false,
    tutorialStep: 0,
};

// ── Chart colors ─────────────────────────────────────────
const CHART_COLORS = [
    '#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6',
    '#ec4899', '#06b6d4', '#f97316', '#14b8a6', '#6366f1',
    '#84cc16', '#e11d48', '#0ea5e9', '#d946ef', '#a3e635',
];

// ── Toast System ─────────────────────────────────────────
function showToast(message, type = 'info', duration = 3500) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    const icons = { success: '✓', error: '✗', info: 'ℹ', warning: '⚠' };
    toast.innerHTML = `<span class="toast-icon">${icons[type] || 'ℹ'}</span><span>${message}</span>`;
    container.appendChild(toast);
    requestAnimationFrame(() => toast.classList.add('toast-show'));
    setTimeout(() => {
        toast.classList.remove('toast-show');
        toast.classList.add('toast-hide');
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ── Featured Questions ───────────────────────────────────
const FEATURED_QUESTIONS = [
    { emoji: '⛽', title: 'Are EVs Really Reducing Oil Consumption?', desc: 'Compare global oil consumption trends with EV adoption rates.', tags: ['Energy', 'Transport', 'Climate'], searchTerms: ['oil consumption', 'renewables'] },
    { emoji: '🌡️', title: 'GDP Growth vs CO2 Emissions', desc: 'Is economic growth still tied to carbon emissions?', tags: ['Economy', 'Climate'], searchTerms: ['GDP', 'CO2 emissions'] },
    { emoji: '🏭', title: 'Renewable Energy: Hype or Reality?', desc: 'How fast are renewables actually growing compared to fossil fuels?', tags: ['Energy', 'Climate'], searchTerms: ['renewables', 'fossil fuel'] },
    { emoji: '👥', title: 'Population Growth vs Resource Use', desc: 'As population grows, does resource consumption keep up?', tags: ['Demographics', 'Energy'], searchTerms: ['population', 'energy per capita'] },
    { emoji: '💰', title: 'Does Money Buy Health?', desc: 'Explore GDP per capita vs life expectancy across countries.', tags: ['Economy', 'Health'], searchTerms: ['GDP per capita', 'life expectancy'] },
    { emoji: '🌾', title: 'Deforestation vs Economic Growth', desc: 'Are developing countries sacrificing forests for GDP?', tags: ['Environment', 'Economy'], searchTerms: ['forest', 'GDP'] },
];

// ── Tutorial Steps ───────────────────────────────────────
const TUTORIAL_STEPS = [
    { title: '👋 Welcome to OCEAN OF DATA!', body: `<p>This platform lets you compare <strong>any publicly available dataset</strong> across countries, continents, and 124 years of history.</p><p>No more manually searching different sources — everything is in one place.</p>` },
    { title: '📊 What is Data Analysis?', body: `<p>Data analysis means looking at numbers over time to spot <strong>patterns</strong>, <strong>trends</strong>, and <strong>relationships</strong>.</p><p>For example: "Is oil consumption going up or down?" — A simple line graph can answer that in seconds.</p>` },
    { title: '📈 How to Read a Graph', body: `<p>A <strong>line graph</strong> shows how values change over time. The horizontal axis is <em>years</em>, the vertical axis is the <em>value</em>.</p><p><strong>Going up</strong> = increasing. <strong>Going down</strong> = decreasing. <strong>Flat</strong> = unchanged.</p><p>When you overlay <em>multiple</em> lines, you can see if two things move together.</p>` },
    { title: '⚠️ Correlation ≠ Causation', body: `<p>Just because two lines move in the same direction does NOT mean one <em>causes</em> the other.</p><p>Example: "Ice cream sales" and "drowning deaths" both go up in summer. Does ice cream cause drowning? Of course not — it's the <em>heat</em>.</p><div class="tip">💡 Always ask: "Is there a logical reason these are connected, or is it just a coincidence?"</div>` },
    { title: '🔬 Your First Analysis', body: `<p>Let's try the EV question: "Are EVs reducing oil consumption?"</p><ol style="text-align:left;color:var(--text-secondary);margin:12px auto;max-width:400px;"><li>Search for <strong>"oil consumption"</strong> in Step 1</li><li>Also search for <strong>"renewables"</strong> and add it</li><li>Select <strong>"World"</strong> in Step 2</li><li>Set time range to <strong>2000 → 2024</strong></li><li>Click <strong>"Analyze & Compare"</strong></li></ol><p>The graph will show you the <em>real</em> picture!</p>` },
    { title: '🎯 Tips for Spotting Misleading Data', body: `<p><strong>Watch out for:</strong></p><ul style="text-align:left;color:var(--text-secondary);margin:12px auto;max-width:420px;"><li><strong>Cherry-picked time ranges</strong> — Always zoom out to the full picture</li><li><strong>Percentage vs absolute</strong> — "50% growth" means nothing if the base was tiny</li><li><strong>Single country vs global</strong> — One country's trend ≠ world trend</li><li><strong>Missing context</strong> — Always check what else changed at the same time</li></ul><div class="tip">💡 This is why we give you data from 1900. The zoom-out view kills the noise!</div>` },
];

// ── Init ─────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initStats();
    initFeaturedQuestions();
    initSearch();
    initGeoSelector();
    initTimeRange();
    initAnalyzeButton();
    initTutorial();
    initSaveQuery();
    initExport();
    initCorrelation();
    initTrendToggle();
    loadSavedQueries();
});

// ── Stats Bar ────────────────────────────────────────────
async function initStats() {
    const bar = document.getElementById('stats-bar');
    try {
        const stats = await api.getStats();
        bar.innerHTML = `
      <span class="stat-item"><span class="stat-value">${stats.indicators.toLocaleString()}</span> <span class="stat-label">Indicators</span></span>
      <span class="stat-item"><span class="stat-value">${stats.entities.toLocaleString()}</span> <span class="stat-label">Countries</span></span>
      <span class="stat-item"><span class="stat-value">${stats.datapoints.toLocaleString()}</span> <span class="stat-label">Data Points</span></span>
      <span class="stat-item"><span class="stat-value">${stats.sources}</span> <span class="stat-label">Sources</span></span>
    `;
    } catch {
        bar.innerHTML = '<span class="stat-item"><span class="stat-label">Connect backend to see live stats</span></span>';
    }
}

// ── Featured Questions ───────────────────────────────────
function initFeaturedQuestions() {
    const grid = document.getElementById('featured-questions');
    grid.innerHTML = FEATURED_QUESTIONS.map((q, i) => `
    <div class="featured-card" data-index="${i}">
      <div class="featured-emoji">${q.emoji}</div>
      <div class="featured-title">${q.title}</div>
      <div class="featured-desc">${q.desc}</div>
      <div class="featured-tags">${q.tags.map(t => `<span class="tag">${t}</span>`).join('')}</div>
    </div>
  `).join('');

    grid.querySelectorAll('.featured-card').forEach(card => {
        card.addEventListener('click', () => {
            const idx = parseInt(card.dataset.index);
            const q = FEATURED_QUESTIONS[idx];
            const input = document.getElementById('indicator-search');
            input.value = q.searchTerms[0];
            input.dispatchEvent(new Event('input'));
            document.getElementById('analysis-section').scrollIntoView({ behavior: 'smooth' });
        });
    });
}

// ── Indicator Search ─────────────────────────────────────
function initSearch() {
    const input = document.getElementById('indicator-search');
    const sourceFilter = document.getElementById('filter-source');
    const catFilter = document.getElementById('filter-category');
    const results = document.getElementById('indicator-results');

    api.getSources().then(sources => {
        Object.keys(sources).forEach(s => {
            const opt = document.createElement('option');
            opt.value = s;
            opt.textContent = sources[s].name;
            sourceFilter.appendChild(opt);
        });
    }).catch(() => { });

    api.getCategories().then(cats => {
        cats.forEach(c => {
            const opt = document.createElement('option');
            opt.value = c;
            opt.textContent = c.charAt(0).toUpperCase() + c.slice(1);
            catFilter.appendChild(opt);
        });
    }).catch(() => { });

    let debounce;
    const doSearch = () => {
        clearTimeout(debounce);
        debounce = setTimeout(async () => {
            const q = input.value.trim();
            if (q.length < 2) { results.innerHTML = ''; return; }
            try {
                results.innerHTML = '<div class="skeleton-list"><div class="skeleton-item"></div><div class="skeleton-item"></div><div class="skeleton-item"></div></div>';
                const items = await api.searchIndicators(q, sourceFilter.value, catFilter.value);
                renderIndicatorResults(items, results);
            } catch {
                results.innerHTML = '<div class="loading">Could not search. Is the backend running?</div>';
            }
        }, 300);
    };

    input.addEventListener('input', doSearch);
    sourceFilter.addEventListener('change', doSearch);
    catFilter.addEventListener('change', doSearch);
}

function renderIndicatorResults(items, container) {
    if (!items.length) {
        container.innerHTML = '<div style="padding:12px;color:var(--text-muted)">No indicators found. Try different keywords.</div>';
        return;
    }
    container.innerHTML = items.map(item => {
        const selected = state.selectedIndicators.some(s => s.id === item.id);
        return `
      <div class="result-item ${selected ? 'selected' : ''}" data-id="${item.id}">
        <div>
          <div class="result-name">${item.indicator_name}</div>
          <div class="result-meta">
            <span class="result-source">${item.source}</span>
            <span>${item.unit || ''}</span>
            <span>${item.category}</span>
          </div>
        </div>
      </div>
    `;
    }).join('');

    container.querySelectorAll('.result-item').forEach(el => {
        el.addEventListener('click', () => {
            const id = parseInt(el.dataset.id);
            const item = items.find(i => i.id === id);
            if (item) toggleIndicator(item);
            el.classList.toggle('selected');
        });
    });
}

function toggleIndicator(item) {
    const idx = state.selectedIndicators.findIndex(s => s.id === item.id);
    if (idx >= 0) {
        state.selectedIndicators.splice(idx, 1);
    } else if (state.selectedIndicators.length < 10) {
        state.selectedIndicators.push(item);
    }
    renderSelectedIndicators();
    updateAnalyzeButton();
}

function renderSelectedIndicators() {
    const container = document.getElementById('selected-indicators');
    container.innerHTML = state.selectedIndicators.map(item => `
    <span class="chip" data-id="${item.id}">
      ${item.indicator_name}
      <span class="chip-remove" data-id="${item.id}">✕</span>
    </span>
  `).join('');

    container.querySelectorAll('.chip-remove').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const id = parseInt(btn.dataset.id);
            state.selectedIndicators = state.selectedIndicators.filter(s => s.id !== id);
            renderSelectedIndicators();
            updateAnalyzeButton();
        });
    });
}

// ── Geo Selector ─────────────────────────────────────────
function initGeoSelector() {
    const levelSelect = document.getElementById('geo-level');
    const continentSelect = document.getElementById('geo-continent');
    const searchInput = document.getElementById('geo-search');
    const results = document.getElementById('entity-results');

    levelSelect.addEventListener('change', () => {
        continentSelect.classList.toggle('hidden', levelSelect.value !== 'country');
        loadEntities();
    });
    continentSelect.addEventListener('change', loadEntities);

    let debounce;
    searchInput.addEventListener('input', () => {
        clearTimeout(debounce);
        debounce = setTimeout(loadEntities, 300);
    });

    loadEntities();

    async function loadEntities() {
        const type = levelSelect.value;
        const continent = continentSelect.value;
        try {
            results.innerHTML = '<div class="skeleton-list"><div class="skeleton-item"></div><div class="skeleton-item"></div></div>';
            let entities = await api.getEntities(type, continent);
            const search = searchInput.value.toLowerCase();
            if (search) {
                entities = entities.filter(e =>
                    e.name.toLowerCase().includes(search) ||
                    (e.iso_code && e.iso_code.toLowerCase().includes(search))
                );
            }
            renderEntityResults(entities, results);
        } catch {
            results.innerHTML = '<div class="loading">Could not load entities. Is the backend running?</div>';
        }
    }
}

function renderEntityResults(items, container) {
    if (!items.length) {
        container.innerHTML = '<div style="padding:12px;color:var(--text-muted)">No entities found.</div>';
        return;
    }
    container.innerHTML = items.slice(0, 50).map(item => {
        const selected = state.selectedEntities.some(s => s.id === item.id);
        return `
      <div class="result-item ${selected ? 'selected' : ''}" data-id="${item.id}">
        <div>
          <div class="result-name">${item.name}</div>
          <div class="result-meta">
            <span>${item.iso_code || ''}</span>
            <span>${item.type}</span>
            ${item.continent ? `<span>${item.continent}</span>` : ''}
          </div>
        </div>
      </div>
    `;
    }).join('');

    container.querySelectorAll('.result-item').forEach(el => {
        el.addEventListener('click', () => {
            const id = parseInt(el.dataset.id);
            const item = items.find(i => i.id === id);
            if (item) toggleEntity(item);
            el.classList.toggle('selected');
        });
    });
}

function toggleEntity(item) {
    const idx = state.selectedEntities.findIndex(s => s.id === item.id);
    if (idx >= 0) {
        state.selectedEntities.splice(idx, 1);
    } else if (state.selectedEntities.length < 20) {
        state.selectedEntities.push(item);
    }
    renderSelectedEntities();
    updateAnalyzeButton();
}

function renderSelectedEntities() {
    const container = document.getElementById('selected-entities');
    container.innerHTML = state.selectedEntities.map(item => `
    <span class="chip entity-chip" data-id="${item.id}">
      ${item.name}
      <span class="chip-remove" data-id="${item.id}">✕</span>
    </span>
  `).join('');

    container.querySelectorAll('.chip-remove').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const id = parseInt(btn.dataset.id);
            state.selectedEntities = state.selectedEntities.filter(s => s.id !== id);
            renderSelectedEntities();
            updateAnalyzeButton();
        });
    });
}

// ── Time Range ───────────────────────────────────────────
function initTimeRange() {
    document.querySelectorAll('.quick-ranges .btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.getElementById('year-start').value = btn.dataset.start;
            document.getElementById('year-end').value = btn.dataset.end;
            document.querySelectorAll('.quick-ranges .btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        });
    });
}

// ── Analyze Button ───────────────────────────────────────
function updateAnalyzeButton() {
    const btn = document.getElementById('btn-analyze');
    btn.disabled = state.selectedIndicators.length === 0 || state.selectedEntities.length === 0;
}

function initAnalyzeButton() {
    const btn = document.getElementById('btn-analyze');
    btn.addEventListener('click', runAnalysis);

    document.getElementById('btn-toggle-chart').addEventListener('click', () => {
        const types = ['line', 'bar'];
        const idx = types.indexOf(state.chartType);
        state.chartType = types[(idx + 1) % types.length];
        if (state.chartInstance) {
            state.chartInstance.config.type = state.chartType;
            state.chartInstance.update();
        }
        showToast(`Chart type: ${state.chartType}`, 'info', 1500);
    });
}

async function runAnalysis() {
    const btn = document.getElementById('btn-analyze');
    const resultsSection = document.getElementById('results-section');
    const yearStart = parseInt(document.getElementById('year-start').value);
    const yearEnd = parseInt(document.getElementById('year-end').value);

    btn.disabled = true;
    btn.innerHTML = '<span class="loading-spinner"></span> Analyzing...';

    try {
        const indicatorIds = state.selectedIndicators.map(i => i.id);
        const entityIds = state.selectedEntities.map(e => e.id);
        const data = await api.compare(indicatorIds, entityIds, yearStart, yearEnd);

        state.lastData = data;
        renderChart(data);
        renderSourcesPanel(data);
        resultsSection.classList.remove('hidden');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
        showToast(`Analysis complete: ${data.length} data points`, 'success');
    } catch (err) {
        showToast('Error: ' + err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<span class="btn-icon">📊</span> Analyze & Compare';
        updateAnalyzeButton();
    }
}

// ── Chart Rendering ──────────────────────────────────────
function renderChart(data) {
    if (state.chartInstance) {
        state.chartInstance.destroy();
    }

    // Group data by unique indicator+entity combos
    const series = {};
    const units = new Set();
    data.forEach(d => {
        const key = `${d.indicator_name} — ${d.entity_name}`;
        if (!series[key]) {
            series[key] = { points: [], unit: d.unit, source: d.source };
        }
        series[key].points.push({ x: d.year, y: d.value });
        if (d.unit) units.add(d.unit);
    });

    // Dual Y-axis when multiple units
    const uniqueUnits = [...units];
    const useDualAxis = uniqueUnits.length === 2;

    // Create datasets
    const datasets = Object.entries(series).map(([label, s], i) => {
        const unitIdx = useDualAxis ? uniqueUnits.indexOf(s.unit) : 0;
        return {
            label: `${label} (${s.unit || ''})`,
            data: s.points.sort((a, b) => a.x - b.x),
            borderColor: CHART_COLORS[i % CHART_COLORS.length],
            backgroundColor: CHART_COLORS[i % CHART_COLORS.length] + '20',
            borderWidth: 2.5,
            pointRadius: 0,
            pointHoverRadius: 5,
            tension: 0.3,
            fill: false,
            yAxisID: useDualAxis ? (unitIdx === 0 ? 'y' : 'y1') : 'y',
        };
    });

    // Add trend lines if enabled
    if (state.showTrend) {
        const trendDatasets = [];
        datasets.forEach((ds, i) => {
            const points = ds.data;
            if (points.length < 3) return;
            const trend = calculateTrendLine(points);
            if (trend) {
                trendDatasets.push({
                    label: `Trend: ${ds.label}`,
                    data: trend,
                    borderColor: CHART_COLORS[i % CHART_COLORS.length],
                    borderWidth: 1.5,
                    borderDash: [8, 4],
                    pointRadius: 0,
                    tension: 0,
                    fill: false,
                    yAxisID: ds.yAxisID,
                });
            }
        });
        datasets.push(...trendDatasets);
    }

    const scales = {
        x: {
            type: 'linear',
            title: { display: true, text: 'Year', color: '#64748b', font: { family: 'Inter', size: 13 } },
            ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 11 }, callback: v => v.toString() },
            grid: { color: 'rgba(148,163,184,0.06)' },
        },
        y: {
            title: { display: true, text: useDualAxis ? uniqueUnits[0] : 'Value', color: '#64748b', font: { family: 'Inter', size: 13 } },
            ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 11 }, callback: v => formatNumber(v) },
            grid: { color: 'rgba(148,163,184,0.06)' },
            position: 'left',
        },
    };

    if (useDualAxis) {
        scales.y1 = {
            title: { display: true, text: uniqueUnits[1], color: '#8b5cf6', font: { family: 'Inter', size: 13 } },
            ticks: { color: '#8b5cf6', font: { family: 'JetBrains Mono', size: 11 }, callback: v => formatNumber(v) },
            grid: { drawOnChartArea: false },
            position: 'right',
        };
    }

    const ctx = document.getElementById('comparison-chart').getContext('2d');
    state.chartInstance = new Chart(ctx, {
        type: state.chartType,
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: {
                    position: 'top',
                    labels: { color: '#94a3b8', font: { family: 'Inter', size: 12 }, usePointStyle: true, padding: 16 },
                },
                tooltip: {
                    backgroundColor: '#1a2035',
                    titleColor: '#f1f5f9',
                    bodyColor: '#94a3b8',
                    borderColor: 'rgba(59,130,246,0.3)',
                    borderWidth: 1,
                    cornerRadius: 8,
                    padding: 12,
                    titleFont: { family: 'Inter', weight: '600' },
                    bodyFont: { family: 'JetBrains Mono', size: 12 },
                    callbacks: {
                        label: function (ctx) {
                            const val = ctx.parsed.y;
                            return ` ${ctx.dataset.label}: ${formatNumber(val)}`;
                        },
                    },
                },
            },
            scales,
        },
    });

    document.getElementById('comparison-chart').parentElement.style.minHeight = '450px';
}

// ── Trend Line (Linear Regression) ───────────────────────
function calculateTrendLine(points) {
    const n = points.length;
    if (n < 2) return null;
    let sx = 0, sy = 0, sxy = 0, sx2 = 0;
    points.forEach(p => {
        sx += p.x; sy += p.y;
        sxy += p.x * p.y; sx2 += p.x * p.x;
    });
    const denom = n * sx2 - sx * sx;
    if (denom === 0) return null;
    const slope = (n * sxy - sx * sy) / denom;
    const intercept = (sy - slope * sx) / n;
    const xs = points.map(p => p.x);
    return [
        { x: Math.min(...xs), y: slope * Math.min(...xs) + intercept },
        { x: Math.max(...xs), y: slope * Math.max(...xs) + intercept },
    ];
}

function initTrendToggle() {
    document.getElementById('btn-toggle-trend').addEventListener('click', () => {
        state.showTrend = !state.showTrend;
        const btn = document.getElementById('btn-toggle-trend');
        btn.classList.toggle('active', state.showTrend);
        if (state.lastData) {
            renderChart(state.lastData);
            showToast(state.showTrend ? 'Trend lines enabled' : 'Trend lines disabled', 'info', 1500);
        }
    });
}

function formatNumber(n) {
    if (n === null || n === undefined) return 'N/A';
    if (Math.abs(n) >= 1e12) return (n / 1e12).toFixed(1) + 'T';
    if (Math.abs(n) >= 1e9) return (n / 1e9).toFixed(1) + 'B';
    if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + 'M';
    if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + 'K';
    return Number(n).toFixed(2);
}

// ── Export PNG & CSV ─────────────────────────────────────
function initExport() {
    document.getElementById('btn-export-png').addEventListener('click', () => {
        if (!state.chartInstance) return;
        const link = document.createElement('a');
        link.download = 'ocean-of-data-chart.png';
        link.href = state.chartInstance.toBase64Image('image/png', 1);
        link.click();
        showToast('Chart exported as PNG', 'success');
    });

    document.getElementById('btn-export-csv').addEventListener('click', () => {
        if (!state.lastData || !state.lastData.length) return;
        const headers = ['year', 'indicator_name', 'entity_name', 'value', 'unit', 'source'];
        const rows = state.lastData.map(d => headers.map(h => {
            const val = d[h];
            return typeof val === 'string' && val.includes(',') ? `"${val}"` : val;
        }).join(','));
        const csv = [headers.join(','), ...rows].join('\n');
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        link.download = 'ocean-of-data-export.csv';
        link.href = URL.createObjectURL(blob);
        link.click();
        showToast('Data exported as CSV', 'success');
    });
}

// ── Correlation Calculator ───────────────────────────────
function initCorrelation() {
    document.getElementById('btn-correlate').addEventListener('click', runCorrelation);
    document.getElementById('btn-close-correlation').addEventListener('click', () => {
        document.getElementById('correlation-panel').classList.add('hidden');
    });
}

async function runCorrelation() {
    if (state.selectedIndicators.length < 2) {
        showToast('Select at least 2 indicators for correlation', 'warning');
        return;
    }
    if (state.selectedEntities.length === 0) {
        showToast('Select at least one entity', 'warning');
        return;
    }

    const panel = document.getElementById('correlation-panel');
    const content = document.getElementById('correlation-content');
    content.innerHTML = '<div class="loading-spinner"></div> Calculating...';
    panel.classList.remove('hidden');

    const ind1 = state.selectedIndicators[0];
    const ind2 = state.selectedIndicators[1];
    const yearStart = parseInt(document.getElementById('year-start').value);
    const yearEnd = parseInt(document.getElementById('year-end').value);

    try {
        const result = await api.correlate(
            ind1.id, ind2.id,
            state.selectedEntities.map(e => e.id),
            yearStart, yearEnd
        );

        const rColor = Math.abs(result.r_value) >= 0.7 ? 'var(--accent-green)' :
            Math.abs(result.r_value) >= 0.4 ? 'var(--accent-amber)' : 'var(--text-muted)';

        content.innerHTML = `
      <div class="corr-grid">
        <div class="corr-stat">
          <div class="corr-value" style="color:${rColor}">${result.r_value.toFixed(3)}</div>
          <div class="corr-label">Pearson r</div>
        </div>
        <div class="corr-stat">
          <div class="corr-value" style="color:${rColor}">${(result.r_squared * 100).toFixed(1)}%</div>
          <div class="corr-label">R² (variance explained)</div>
        </div>
        <div class="corr-stat">
          <div class="corr-value">${result.n_points}</div>
          <div class="corr-label">Data pairs</div>
        </div>
      </div>
      <div class="corr-interp">
        <strong>${result.indicator_x}</strong> vs <strong>${result.indicator_y}</strong><br>
        ${result.interpretation}
      </div>
    `;
        showToast('Correlation calculated', 'success');
    } catch (err) {
        content.innerHTML = `<div style="color:var(--accent-red);padding:12px">Error: ${err.message}</div>`;
        showToast('Correlation failed: ' + err.message, 'error');
    }
}

// ── Sources Panel ────────────────────────────────────────
function renderSourcesPanel(data) {
    const panel = document.getElementById('data-sources-panel');
    const sources = {};
    data.forEach(d => {
        if (!sources[d.source]) {
            sources[d.source] = { source: d.source, url: d.source_url, license: d.source_license, indicators: new Set() };
        }
        sources[d.source].indicators.add(d.indicator_name);
    });

    panel.innerHTML = `
    <h3 style="margin-bottom:12px;font-size:1rem;">ℹ️ Data Sources Used in This Analysis</h3>
    ${Object.values(sources).map(s => `
      <div class="source-item">
        <span class="source-badge">${s.source}</span>
        <div class="source-details">
          <div class="source-name">Indicators: ${[...s.indicators].join(', ')}</div>
          ${s.url ? `<a href="${s.url}" target="_blank" class="source-url">${s.url}</a>` : ''}
          ${s.license ? `<div class="source-license">📜 License: ${s.license}</div>` : ''}
        </div>
      </div>
    `).join('')}
  `;
}

// ── Tutorial ─────────────────────────────────────────────
function initTutorial() {
    const modal = document.getElementById('tutorial-modal');
    const content = document.getElementById('tutorial-content');
    const progress = document.getElementById('tutorial-progress');
    const prevBtn = document.getElementById('btn-prev-tutorial');
    const nextBtn = document.getElementById('btn-next-tutorial');

    document.getElementById('btn-start-tutorial').addEventListener('click', () => {
        state.tutorialStep = 0;
        renderTutorialStep();
        modal.classList.remove('hidden');
    });

    document.getElementById('btn-dismiss-tutorial').addEventListener('click', () => {
        document.getElementById('tutorial-banner').classList.add('hidden');
    });

    document.getElementById('btn-close-tutorial').addEventListener('click', () => {
        modal.classList.add('hidden');
    });

    prevBtn.addEventListener('click', () => {
        if (state.tutorialStep > 0) { state.tutorialStep--; renderTutorialStep(); }
    });

    nextBtn.addEventListener('click', () => {
        if (state.tutorialStep < TUTORIAL_STEPS.length - 1) {
            state.tutorialStep++;
            renderTutorialStep();
        } else {
            modal.classList.add('hidden');
            document.getElementById('tutorial-banner').classList.add('hidden');
        }
    });

    function renderTutorialStep() {
        const step = TUTORIAL_STEPS[state.tutorialStep];
        content.innerHTML = `<div class="tutorial-step"><h2>${step.title}</h2>${step.body}</div>`;
        progress.textContent = `${state.tutorialStep + 1} / ${TUTORIAL_STEPS.length}`;
        prevBtn.style.visibility = state.tutorialStep === 0 ? 'hidden' : 'visible';
        nextBtn.textContent = state.tutorialStep === TUTORIAL_STEPS.length - 1 ? 'Finish ✓' : 'Next →';
    }
}

// ── Save Query ───────────────────────────────────────────
function initSaveQuery() {
    const modal = document.getElementById('save-modal');

    document.getElementById('btn-save-query').addEventListener('click', () => {
        modal.classList.remove('hidden');
    });

    document.getElementById('btn-close-save').addEventListener('click', () => {
        modal.classList.add('hidden');
    });

    document.getElementById('btn-confirm-save').addEventListener('click', async () => {
        const title = document.getElementById('save-title').value.trim();
        if (!title) { showToast('Please enter a title', 'warning'); return; }

        try {
            await api.saveQuery({
                title,
                description: document.getElementById('save-description').value.trim(),
                config: {
                    indicator_ids: state.selectedIndicators.map(i => i.id),
                    entity_ids: state.selectedEntities.map(e => e.id),
                    year_start: parseInt(document.getElementById('year-start').value),
                    year_end: parseInt(document.getElementById('year-end').value),
                    indicator_names: state.selectedIndicators.map(i => i.indicator_name),
                    entity_names: state.selectedEntities.map(e => e.name),
                },
                is_public: document.getElementById('save-public').checked,
            });
            modal.classList.add('hidden');
            loadSavedQueries();
            showToast('Query saved successfully!', 'success');
        } catch (err) {
            showToast('Error saving: ' + err.message, 'error');
        }
    });
}

// ── Saved Queries Gallery ────────────────────────────────
async function loadSavedQueries() {
    const container = document.getElementById('saved-queries');
    try {
        const queries = await api.listQueries();
        if (!queries.length) {
            container.innerHTML = '<div style="color:var(--text-muted);padding:20px;">No community analyses yet. Be the first to save one!</div>';
            return;
        }
        container.innerHTML = queries.map(q => `
      <div class="query-card" data-id="${q.id}">
        <div class="query-title">${q.title}</div>
        <div class="query-desc">${q.description || ''}</div>
        <div class="query-meta">
          <span>${q.config.indicator_names?.join(', ') || ''}</span>
          <span class="query-likes">❤️ ${q.likes}</span>
        </div>
        <button class="btn btn-sm btn-load-query" data-id="${q.id}">▶ Load & Run</button>
      </div>
    `).join('');

        // Click to load & run saved query
        container.querySelectorAll('.btn-load-query').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.stopPropagation();
                const qid = btn.dataset.id;
                try {
                    const q = await api.getQuery(qid);
                    if (q.config) {
                        // Load the query config
                        document.getElementById('year-start').value = q.config.year_start || 1960;
                        document.getElementById('year-end').value = q.config.year_end || 2024;

                        // Run the comparison directly
                        const data = await api.compare(
                            q.config.indicator_ids,
                            q.config.entity_ids,
                            q.config.year_start || 1960,
                            q.config.year_end || 2024
                        );
                        state.lastData = data;
                        renderChart(data);
                        renderSourcesPanel(data);
                        document.getElementById('results-section').classList.remove('hidden');
                        document.getElementById('results-section').scrollIntoView({ behavior: 'smooth' });
                        showToast(`Loaded: ${q.title}`, 'success');
                    }
                } catch (err) {
                    showToast('Error loading query: ' + err.message, 'error');
                }
            });
        });
    } catch {
        container.innerHTML = '<div style="color:var(--text-muted);padding:20px;">Connect backend to see community analyses.</div>';
    }
}
