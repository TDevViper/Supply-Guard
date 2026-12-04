import { useState } from 'react';
import { CATEGORY_ICON as CI, flagFor } from '../constants';
import { submitFeedback } from '../services/api';
import { toast } from './Toast';

const RC = {
  high: { color: '#ef4444', bg: 'rgba(239,68,68,0.07)', border: 'rgba(239,68,68,0.2)', label: 'CRITICAL' },
  medium: { color: '#f59e0b', bg: 'rgba(245,158,11,0.07)', border: 'rgba(245,158,11,0.2)', label: 'WARNING' },
  low: { color: '#10b981', bg: 'rgba(16,185,129,0.07)', border: 'rgba(16,185,129,0.2)', label: 'STABLE' },
};

export default function AlertCard({ item, onLocateCountry }) {
  const cfg = RC[item.risk] || RC.medium;
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  const [corrRisk, setCorrRisk] = useState(item.risk || 'medium');
  const [corrCategory, setCorrCategory] = useState(item.category || 'transport');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const explanation = item.explanation || `Classified via ${item.method || 'rules'}`;
  const hasSourceUrl = typeof item.url === 'string' && /^https?:\/\//i.test(item.url);

  const handleCardActivate = () => {
    setExpanded(v => !v);
    onLocateCountry?.(item.country);
  };

  const handleSave = async (e) => {
    e.stopPropagation();
    if (saving) return;
    setSaving(true);
    try {
      await submitFeedback({
        headline_id: item.id,
        corrected_risk: corrRisk,
        corrected_category: corrCategory,
      });
      setSaved(true);
      setEditing(false);
      toast('Correction saved for future labelling ✓', 'success');
    } catch {
      toast('Could not save feedback', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      role="button"
      tabIndex={0}
      aria-expanded={expanded}
      onClick={handleCardActivate}
      onKeyDown={e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handleCardActivate();
        }
      }}
      title={explanation}
      style={{
        display: 'flex', flexDirection: 'column', gap: 8,
        padding: '12px 14px', borderRadius: 12,
        border: `1px solid ${cfg.border}`, background: cfg.bg,
        cursor: 'pointer', transition: 'all 0.2s',
      }}
      onMouseEnter={e => { e.currentTarget.style.transform = 'translateX(3px)'; e.currentTarget.style.borderColor = cfg.color + '55'; }}
      onMouseLeave={e => { e.currentTarget.style.transform = 'none'; e.currentTarget.style.borderColor = cfg.border; }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div aria-hidden="true" style={{ minWidth: 36, height: 36, borderRadius: 8, fontSize: 16, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--surface2)', border: `1px solid ${cfg.border}` }}>
          {CI[item.category] || '📡'}
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', lineHeight: 1.3 }} title={item.title}>{item.title}</div>
            {item.risk === 'high' && <span aria-hidden="true" style={{ width: 6, height: 6, borderRadius: '50%', background: '#ef4444', flexShrink: 0, boxShadow: '0 0 6px #ef4444', animation: 'pulse 1.5s infinite' }} />}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 10, color: 'var(--muted2)', fontFamily: 'Space Mono,monospace', flexWrap: 'wrap' }}>
            <span>{flagFor(item.country)} {item.country}</span>
            <span style={{ color: 'var(--muted)' }}>·</span>
            <span style={{ textTransform: 'capitalize' }}>{item.category}</span>
            <span style={{ color: 'var(--muted)' }}>·</span>
            <span>{item.time}</span>
            {(item.source_count || 1) > 1 && (
              <>
                <span style={{ color: 'var(--muted)' }}>·</span>
                <span style={{ color: 'var(--blue)', fontWeight: 700 }}>{item.source_count} sources</span>
              </>
            )}
            {hasSourceUrl && (
              <>
                <span style={{ color: 'var(--muted)' }}>·</span>
                <a
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={e => e.stopPropagation()}
                  aria-label={`Open source article for ${item.title}`}
                  style={{ color: 'var(--blue)', fontWeight: 700, textDecoration: 'none' }}
                >
                  Source ↗
                </a>
              </>
            )}
          </div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6, flexShrink: 0 }}>
          <span style={{ fontSize: 9, fontFamily: 'Space Mono,monospace', fontWeight: 700, padding: '3px 7px', borderRadius: 4, letterSpacing: 0.5, color: cfg.color, border: `1px solid ${cfg.border}`, background: 'var(--bg)' }}>{cfg.label}</span>
          <div style={{ width: 44, height: 3, background: 'var(--surface2)', borderRadius: 2, overflow: 'hidden' }}>
            <div style={{ height: '100%', borderRadius: 2, background: cfg.color, width: item.risk === 'high' ? '100%' : item.risk === 'medium' ? '60%' : '25%' }} />
          </div>
        </div>
      </div>

      {expanded && (
        <div
          onClick={e => e.stopPropagation()}
          style={{
            borderTop: '1px solid var(--border)',
            paddingTop: 8,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
            fontSize: 11,
            color: 'var(--text2)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8, flexWrap: 'wrap' }}>
            <div>
              <strong style={{ color: 'var(--text)' }}>Why: </strong>
              <span>{explanation}</span>
            </div>
            {item.method !== 'mock' && (
              <button
                type="button"
                onClick={() => setEditing(v => !v)}
                style={{
                  fontSize: 10,
                  fontFamily: 'Space Mono,monospace',
                  padding: '3px 8px',
                  borderRadius: 6,
                  border: '1px solid var(--border2)',
                  background: 'var(--surface2)',
                  color: saved ? 'var(--green)' : 'var(--blue)',
                  cursor: 'pointer',
                  flexShrink: 0,
                }}
              >
                {saved ? 'Saved ✓' : 'Wrong rating?'}
              </button>
            )}
          </div>

          {editing && (
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
              <select
                aria-label="Corrected risk"
                value={corrRisk}
                onChange={e => setCorrRisk(e.target.value)}
                style={{ background: 'var(--surface2)', color: 'var(--text)', border: '1px solid var(--border2)', borderRadius: 6, padding: '4px 8px', fontSize: 11 }}
              >
                <option value="high">high</option>
                <option value="medium">medium</option>
                <option value="low">low</option>
              </select>
              <select
                aria-label="Corrected category"
                value={corrCategory}
                onChange={e => setCorrCategory(e.target.value)}
                style={{ background: 'var(--surface2)', color: 'var(--text)', border: '1px solid var(--border2)', borderRadius: 6, padding: '4px 8px', fontSize: 11 }}
              >
                <option value="weather">weather</option>
                <option value="war">war</option>
                <option value="transport">transport</option>
                <option value="politics">politics</option>
              </select>
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                style={{
                  fontSize: 10,
                  fontFamily: 'Space Mono,monospace',
                  padding: '4px 10px',
                  borderRadius: 6,
                  border: 'none',
                  background: 'var(--blue)',
                  color: '#fff',
                  cursor: 'pointer',
                }}
              >
                {saving ? 'Saving…' : 'Save'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
