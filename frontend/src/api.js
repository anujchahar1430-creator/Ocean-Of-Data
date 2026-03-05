/**
 * OCEAN OF DATA — API Client
 * Communicates with the FastAPI backend.
 */

const BASE = '/api';

async function request(path, options = {}) {
    const res = await fetch(`${BASE}${path}`, {
        headers: { 'Content-Type': 'application/json' },
        ...options,
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || 'API Error');
    }
    return res.json();
}

export const api = {
    // Stats
    getStats: () => request('/stats'),
    getSources: () => request('/sources'),
    getCategories: () => request('/categories'),

    // Indicators
    searchIndicators: (q = '', source = '', category = '', limit = 50) => {
        const params = new URLSearchParams();
        if (q) params.set('q', q);
        if (source) params.set('source', source);
        if (category) params.set('category', category);
        params.set('limit', limit);
        return request(`/indicators?${params}`);
    },

    // Entities
    getEntities: (type = '', continent = '', parentIso = '') => {
        const params = new URLSearchParams();
        if (type) params.set('type', type);
        if (continent) params.set('continent', continent);
        if (parentIso) params.set('parent_iso', parentIso);
        return request(`/entities?${params}`);
    },

    // Compare (core feature!)
    compare: (indicatorIds, entityIds, yearStart, yearEnd) =>
        request('/compare', {
            method: 'POST',
            body: JSON.stringify({
                indicator_ids: indicatorIds,
                entity_ids: entityIds,
                year_start: yearStart,
                year_end: yearEnd,
            }),
        }),

    // Correlation calculator
    correlate: (indicatorIdX, indicatorIdY, entityIds, yearStart, yearEnd) =>
        request('/correlate', {
            method: 'POST',
            body: JSON.stringify({
                indicator_id_x: indicatorIdX,
                indicator_id_y: indicatorIdY,
                entity_ids: entityIds,
                year_start: yearStart,
                year_end: yearEnd,
            }),
        }),

    // Saved queries
    listQueries: (limit = 20) => request(`/queries?limit=${limit}`),
    getQuery: (id) => request(`/queries/${id}`),
    saveQuery: (data) => request('/queries', { method: 'POST', body: JSON.stringify(data) }),
    likeQuery: (id) => request(`/queries/${id}/like`, { method: 'POST' }),
};
