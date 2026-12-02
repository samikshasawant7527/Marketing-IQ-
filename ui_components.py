"""UI components for Marketing IQ: animated CCv2 KPI cards and ECharts visuals."""
from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd
import streamlit as st
from streamlit_echarts import st_echarts


def _render_echarts(options: dict[str, Any], height: int = 400, key: str | None = None, alt: str | None = None) -> None:
    """Render an Apache ECharts option spec using the supported Streamlit component.

    Streamlit itself has no ``st.echarts_chart`` API; ECharts is provided by
    the third-party ``streamlit-echarts`` component. ``alt`` is retained for
    call-site compatibility because the component does not expose that arg.
    """
    st_echarts(options=options, height=f"{int(height)}px", key=key)

# Palette aligned with .streamlit/config.toml
NAVY = "#0B1530"
NAVY2 = "#132447"
BLUE = "#2563EB"
SKY = "#0EA5E9"
CYAN = "#06B6D4"
MINT = "#10B981"
AMBER = "#F59E0B"
CORAL = "#F43F5E"
SLATE = "#64748B"
INK = "#13203B"
MUTED = "#64748B"
GRID_LINE = "#E8EEF6"

CHART_PALETTE = [BLUE, SKY, MINT, AMBER, CORAL, "#8B5CF6", SLATE]

# ---------------------------------------------------------------------------
# CCv2 KPI CARD GRID (viewport entry reveal + real numeric count-up)
# ---------------------------------------------------------------------------

_KPI_HTML = """
<div id="miq-kpi-root" class="miq-grid"></div>
"""

_KPI_CSS = """
:host {
  display: block;
  width: 100%;
  font-family: var(--st-font, 'Inter', -apple-system, BlinkMacSystemFont, sans-serif);
}

.miq-grid {
  display: grid;
  grid-template-columns: repeat(var(--cols, 4), minmax(0, 1fr));
  gap: 14px;
  width: 100%;
  padding: 2px 2px 6px 2px;
  box-sizing: border-box;
}

@media (max-width: 1120px) {
  .miq-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .miq-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.miq-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 124px;
  padding: 16px 18px 14px 18px;
  background: var(--st-secondary-background-color, #ffffff);
  border: 1px solid var(--st-border-color, #E2E8F0);
  border-radius: 14px;
  box-shadow: 0 4px 14px rgba(11, 21, 48, 0.04);
  box-sizing: border-box;
  overflow: hidden;
  opacity: 0;
  transform: translateY(18px);
  transition:
    opacity 0.55s cubic-bezier(0.22, 1, 0.36, 1),
    transform 0.55s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.25s ease,
    border-color 0.25s ease;
  will-change: opacity, transform;
}

.miq-card::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: var(--tone-accent, #2563EB);
  opacity: 0.85;
}

.miq-card.is-visible {
  opacity: 1;
  transform: translateY(0);
}

.miq-card.is-visible:hover {
  transform: translateY(-4px);
  border-color: var(--tone-border, rgba(37, 99, 235, 0.35));
  box-shadow: 0 12px 26px var(--tone-glow, rgba(37, 99, 235, 0.13));
}

.miq-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.miq-label {
  font-size: 0.80rem;
  font-weight: 600;
  color: #52627D;
  line-height: 1.3;
  letter-spacing: 0.01em;
}

.miq-icon {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--tone-soft, rgba(37, 99, 235, 0.10));
  color: var(--tone-accent, #2563EB);
}

.miq-icon svg {
  width: 17px;
  height: 17px;
  stroke-width: 2.1;
}

.miq-value {
  margin-top: 10px;
  font-size: 1.72rem;
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: -0.02em;
  color: #0B1530;
  font-variant-numeric: tabular-nums;
  word-break: break-word;
}

.miq-value.is-text {
  font-size: 1.35rem;
}

.miq-help {
  margin-top: 8px;
  font-size: 0.74rem;
  line-height: 1.35;
  color: #6B7A94;
}

@media (prefers-reduced-motion: reduce) {
  .miq-card {
    opacity: 1 !important;
    transform: none !important;
    transition: none !important;
  }
}
"""

_KPI_JS = """
const TONES = {
  blue:  { accent: '#2563EB', soft: 'rgba(37, 99, 235, 0.10)', glow: 'rgba(37, 99, 235, 0.14)', border: 'rgba(37, 99, 235, 0.35)' },
  navy:  { accent: '#132447', soft: 'rgba(19, 36, 71, 0.09)',  glow: 'rgba(19, 36, 71, 0.14)',  border: 'rgba(19, 36, 71, 0.32)' },
  teal:  { accent: '#0EA5E9', soft: 'rgba(14, 165, 233, 0.11)', glow: 'rgba(14, 165, 233, 0.15)', border: 'rgba(14, 165, 233, 0.35)' },
  mint:  { accent: '#10B981', soft: 'rgba(16, 185, 129, 0.11)', glow: 'rgba(16, 185, 129, 0.15)', border: 'rgba(16, 185, 129, 0.35)' },
  amber: { accent: '#D97706', soft: 'rgba(245, 158, 11, 0.13)', glow: 'rgba(245, 158, 11, 0.15)', border: 'rgba(245, 158, 11, 0.38)' },
  coral: { accent: '#E11D48', soft: 'rgba(244, 63, 94, 0.11)',  glow: 'rgba(244, 63, 94, 0.15)',  border: 'rgba(244, 63, 94, 0.35)' }
};

const ICONS = {
  wallet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/></svg>',
  revenue: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>',
  orders: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/></svg>',
  roas: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
  impressions: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
  clicks: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="m9 9 5 12 1.8-5.2L21 14Z"/><path d="M7.2 2.2 8 5.1"/><path d="m5.1 8-2.9-.8"/><path d="M14 4.1 12 6"/><path d="m6 12-1.9 2"/></svg>',
  ctr: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><line x1="19" x2="5" y1="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/></svg>',
  cpa: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 17.5v-11"/></svg>',
  channel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/></svg>',
  sessions: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" x2="16" y1="21" y2="21"/><line x1="12" x2="12" y1="17" y2="21"/></svg>',
  users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  touchpoints: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M18 11V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2"/><path d="M14 10V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v2"/><path d="M10 10.5V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>',
  refund: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>',
  net: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></svg>',
  database: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/></svg>',
  gap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M16 16v4a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2h4"/><rect width="12" height="12" x="10" y="2" rx="2"/></svg>'
};

const STORE = new WeakMap();

function formatCount(val, prefix, suffix, decimals) {
  const abs = Math.abs(val);
  const formatted = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  }).format(abs);
  const sign = val < 0 ? '-' : '';
  return `${sign}${prefix}${formatted}${suffix}`;
}

export default function (component) {
  const { data, parentElement } = component;
  const root = parentElement.querySelector('#miq-kpi-root');
  if (!root || !data) return;

  let state = STORE.get(parentElement);
  if (!state) {
    state = {
      animatedFormatted: new Map(),
      lastNumeric: new Map(),
      rafIds: new Map(),
      observer: null,
      fallbackTimer: null,
    };
    STORE.set(parentElement, state);
  }

  if (state.observer) {
    state.observer.disconnect();
    state.observer = null;
  }
  if (state.fallbackTimer) {
    clearTimeout(state.fallbackTimer);
    state.fallbackTimer = null;
  }

  const items = Array.isArray(data.items) ? data.items : [];
  const cols = Number(data.cols) || 4;
  root.style.setProperty('--cols', String(cols));

  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const animateValue = (el, id, startVal, targetVal, prefix, suffix, decimals, finalFormatted, durationMs) => {
    const existingRaf = state.rafIds.get(id);
    if (existingRaf) {
      cancelAnimationFrame(existingRaf);
      state.rafIds.delete(id);
    }
    if (reducedMotion || targetVal === null || targetVal === undefined || Number.isNaN(targetVal)) {
      el.textContent = finalFormatted;
      state.animatedFormatted.set(id, finalFormatted);
      if (typeof targetVal === 'number') state.lastNumeric.set(id, targetVal);
      return;
    }

    const startTime = performance.now();
    const tick = (now) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      const current = startVal + (targetVal - startVal) * eased;
      el.textContent = t < 1 ? formatCount(current, prefix, suffix, decimals) : finalFormatted;
      if (t < 1) {
        const raf = requestAnimationFrame(tick);
        state.rafIds.set(id, raf);
      } else {
        state.rafIds.delete(id);
        state.animatedFormatted.set(id, finalFormatted);
        state.lastNumeric.set(id, targetVal);
      }
    };
    const raf = requestAnimationFrame(tick);
    state.rafIds.set(id, raf);
  };

  root.replaceChildren();

  const pendingCards = [];

  items.forEach((item, index) => {
    const tone = TONES[item.tone] || TONES.blue;
    const card = document.createElement('div');
    card.className = 'miq-card';
    card.style.setProperty('--tone-accent', tone.accent);
    card.style.setProperty('--tone-soft', tone.soft);
    card.style.setProperty('--tone-glow', tone.glow);
    card.style.setProperty('--tone-border', tone.border);

    const top = document.createElement('div');
    top.className = 'miq-top';

    const labelEl = document.createElement('div');
    labelEl.className = 'miq-label';
    labelEl.textContent = item.label || '';

    const iconEl = document.createElement('div');
    iconEl.className = 'miq-icon';
    iconEl.innerHTML = ICONS[item.icon] || ICONS.roas;

    top.appendChild(labelEl);
    top.appendChild(iconEl);

    const valEl = document.createElement('div');
    valEl.className = 'miq-value' + (item.value === null || item.value === undefined ? ' is-text' : '');

    const helpEl = document.createElement('div');
    helpEl.className = 'miq-help';
    helpEl.textContent = item.help || '';

    card.appendChild(top);
    card.appendChild(valEl);
    if (item.help) card.appendChild(helpEl);
    root.appendChild(card);

    const prevFormatted = state.animatedFormatted.get(item.id);
    const hasNumeric = typeof item.value === 'number' && Number.isFinite(item.value);

    if (reducedMotion) {
      card.classList.add('is-visible');
      valEl.textContent = item.formatted;
      state.animatedFormatted.set(item.id, item.formatted);
      if (hasNumeric) state.lastNumeric.set(item.id, item.value);
    } else if (prevFormatted === item.formatted) {
      // Unchanged value across an unrelated Streamlit rerun: keep visible without replaying.
      card.style.transition = 'box-shadow 0.25s ease, border-color 0.25s ease, transform 0.25s ease';
      card.classList.add('is-visible');
      valEl.textContent = item.formatted;
    } else if (prevFormatted !== undefined) {
      // Filter changed value on an already-mounted card: morph smoothly from previous value.
      card.classList.add('is-visible');
      const startFrom = state.lastNumeric.has(item.id) ? state.lastNumeric.get(item.id) : 0;
      valEl.textContent = hasNumeric ? formatCount(startFrom, item.prefix || '', item.suffix || '', item.decimals || 0) : item.formatted;
      animateValue(valEl, item.id, startFrom, item.value, item.prefix || '', item.suffix || '', item.decimals || 0, item.formatted, 550);
    } else {
      // First entry for this card: animate when entering viewport.
      card.style.transitionDelay = `${index * 55}ms`;
      valEl.textContent = hasNumeric
        ? formatCount(0, item.prefix || '', item.suffix || '', item.decimals || 0)
        : item.formatted;
      pendingCards.push({ card, valEl, item });
    }
  });

  if (pendingCards.length > 0) {
    const revealCard = (entryObj) => {
      if (entryObj.card.dataset.revealed === '1') return;
      entryObj.card.dataset.revealed = '1';
      entryObj.card.classList.add('is-visible');
      animateValue(
        entryObj.valEl,
        entryObj.item.id,
        0,
        entryObj.item.value,
        entryObj.item.prefix || '',
        entryObj.item.suffix || '',
        entryObj.item.decimals || 0,
        entryObj.item.formatted,
        920
      );
    };

    if ('IntersectionObserver' in window) {
      const byEl = new Map(pendingCards.map((obj) => [obj.card, obj]));
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const obj = byEl.get(entry.target);
            if (obj) revealCard(obj);
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });
      pendingCards.forEach((obj) => observer.observe(obj.card));
      state.observer = observer;
    }

    // Safety check for already-visible cards if observer fires late inside nested scrollers.
    state.fallbackTimer = setTimeout(() => {
      pendingCards.forEach((obj) => {
        const rect = obj.card.getBoundingClientRect();
        if (rect.top < window.innerHeight + 60 && rect.bottom > -60) {
          revealCard(obj);
        }
      });
    }, 320);
  }

  return () => {
    if (state.observer) {
      state.observer.disconnect();
      state.observer = null;
    }
    if (state.fallbackTimer) {
      clearTimeout(state.fallbackTimer);
      state.fallbackTimer = null;
    }
    state.rafIds.forEach((raf) => cancelAnimationFrame(raf));
    state.rafIds.clear();
  };
}
"""

_KPI_GRID_COMPONENT = st.components.v2.component(
    "miq_kpi_grid",
    html=_KPI_HTML,
    css=_KPI_CSS,
    js=_KPI_JS,
)


def _parse_metric_parts(formatted: str) -> tuple[float | None, str, str, int]:
    """Extract numeric value, prefix, suffix, and decimal count from a formatted string."""
    s = str(formatted).strip()
    if not s or s == "—":
        return None, "", "", 0
    m = re.match(r"^(-?₹?)(-?[\d,]+(?:\.(\d+))?)(x|%)?$", s)
    if not m:
        return None, "", "", 0
    raw_prefix, num_str, frac, suffix = m.group(1), m.group(2), m.group(3), m.group(4) or ""
    sign = -1.0 if raw_prefix.startswith("-") else 1.0
    prefix = raw_prefix.lstrip("-")
    try:
        val = sign * float(num_str.replace(",", ""))
    except ValueError:
        return None, "", "", 0
    decimals = len(frac) if frac else 0
    return val, prefix, suffix, decimals


def kpi_grid(
    items: list[dict[str, Any]] | list[tuple[str, str, str]],
    ncols: int = 4,
    key: str = "kpi_grid",
) -> None:
    """Render an animated, viewport-aware KPI card grid using CCv2.

    Accepts either (label, formatted_value, help_text) tuples or rich dicts with
    optional ``icon`` and ``tone`` fields.
    """
    payload_items: list[dict[str, Any]] = []
    for idx, entry in enumerate(items):
        if isinstance(entry, dict):
            label = str(entry["label"])
            formatted = str(entry["value"])
            help_text = str(entry.get("help", ""))
            icon = str(entry.get("icon", "roas"))
            tone = str(entry.get("tone", "blue"))
        else:
            label, formatted, help_text = entry
            icon = "roas"
            tone = "blue"

        num_val, prefix, suffix, decimals = _parse_metric_parts(formatted)
        payload_items.append(
            {
                "id": f"{key}_{idx}_{label}",
                "label": label,
                "formatted": formatted,
                "value": num_val,
                "prefix": prefix,
                "suffix": suffix,
                "decimals": decimals,
                "help": help_text,
                "icon": icon,
                "tone": tone,
            }
        )

    _KPI_GRID_COMPONENT(
        key=key,
        data={"items": payload_items, "cols": ncols},
    )


# ---------------------------------------------------------------------------
# STRUCTURAL UI HELPERS
# ---------------------------------------------------------------------------

def inject_global_styles() -> None:
    """Apply minimal, targeted CSS for custom HTML hero, insight cards, and chrome."""
    st.html(
        f"""
        <style>
        #MainMenu, footer {{ visibility: hidden; }}
        .miq-hero {{
            background: linear-gradient(118deg, {NAVY} 0%, {NAVY2} 62%, #1D3E6E 100%);
            border: 1px solid #233B66;
            border-radius: 20px;
            padding: 24px 28px;
            margin-bottom: 18px;
            box-shadow: 0 14px 34px rgba(11, 21, 48, 0.14);
        }}
        .miq-hero-top {{
            display: flex;
            flex-wrap: wrap;
            align-items: flex-start;
            justify-content: space-between;
            gap: 14px;
        }}
        .miq-hero-kicker {{
            color: #93C5FD;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.15em;
            text-transform: uppercase;
        }}
        .miq-hero-title {{
            color: #FFFFFF;
            font-size: 1.95rem;
            line-height: 1.18;
            font-weight: 800;
            margin: 6px 0 6px 0;
            letter-spacing: -0.02em;
        }}
        .miq-hero-sub {{
            color: #CBD5E1;
            font-size: 0.94rem;
            margin: 0;
            max-width: 720px;
        }}
        .miq-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 14px;
        }}
        .miq-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: rgba(59, 130, 246, 0.16);
            color: #E2E8F0;
            border: 1px solid rgba(147, 197, 253, 0.26);
            border-radius: 999px;
            padding: 4px 11px;
            font-size: 0.75rem;
            font-weight: 500;
        }}
        .miq-pill-live {{
            background: rgba(16, 185, 129, 0.18);
            border-color: rgba(110, 231, 183, 0.35);
            color: #D1FAE5;
        }}
        .miq-section-kicker {{
            color: {BLUE};
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            margin-bottom: 2px;
        }}
        .miq-section-title {{
            color: {NAVY};
            font-size: 1.52rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0 0 4px 0;
        }}
        .miq-section-desc {{
            color: {MUTED};
            font-size: 0.92rem;
            margin: 0 0 14px 0;
        }}
        .miq-chart-title {{
            color: {NAVY};
            font-size: 1.03rem;
            font-weight: 700;
            margin: 0 0 2px 0;
        }}
        .miq-chart-sub {{
            color: {MUTED};
            font-size: 0.80rem;
            margin: 0 0 8px 0;
        }}
        .miq-insight {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid {BLUE};
            border-radius: 13px;
            padding: 14px 16px;
            height: 100%;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.035);
            color: {INK};
            transition: transform 0.22s ease, box-shadow 0.22s ease;
        }}
        .miq-insight:hover {{
            transform: translateY(-3px);
            box-shadow: 0 10px 22px rgba(15, 23, 42, 0.08);
        }}
        .miq-insight-good {{ border-left-color: {MINT}; }}
        .miq-insight-warn {{ border-left-color: {AMBER}; }}
        .miq-insight-risk {{ border-left-color: {CORAL}; }}
        .miq-insight-info {{ border-left-color: {SKY}; }}
        .miq-insight-head {{
            font-weight: 700;
            font-size: 0.94rem;
            color: {NAVY};
            margin-bottom: 5px;
        }}
        .miq-insight-body {{
            font-size: 0.86rem;
            line-height: 1.48;
            color: #334155;
        }}
        .miq-lineage {{
            background: linear-gradient(135deg, {NAVY} 0%, {NAVY2} 100%);
            color: #E2E8F0;
            border: 1px solid #233B66;
            border-radius: 14px;
            padding: 18px 20px;
            line-height: 1.58;
            font-size: 0.89rem;
        }}
        .miq-lineage strong {{
            color: #93C5FD;
        }}
        .miq-footer {{
            text-align: center;
            color: {MUTED};
            font-size: 0.78rem;
            padding: 18px 0 6px 0;
            border-top: 1px solid #E2E8F0;
            margin-top: 22px;
        }}
        </style>
        """
    )


def hero_banner(
    active_source: str,
    selected_platforms: int,
    total_platforms: int,
    selected_campaigns: int,
    total_campaigns: int,
) -> None:
    """Render the top SaaS command-center banner."""
    source_cls = "miq-pill miq-pill-live" if "Live" in active_source else "miq-pill"
    st.html(
        f"""
        <div class="miq-hero">
          <div class="miq-hero-top">
            <div>
              <div class="miq-hero-kicker">Marketing performance · Customer intelligence · Decision support</div>
              <div class="miq-hero-title">Marketing IQ — Digital Marketing Intelligence</div>
              <p class="miq-hero-sub">
                Unified analytics workspace for campaign efficiency, channel economics, customer journeys, and gross-to-net revenue reconciliation.
              </p>
            </div>
          </div>
          <div class="miq-pills">
            <span class="miq-pill">5 integrated datasets</span>
            <span class="{source_cls}">Source: {active_source}</span>
            <span class="miq-pill">Channels: {selected_platforms}/{total_platforms}</span>
            <span class="miq-pill">Campaigns: {selected_campaigns}/{total_campaigns}</span>
            <span class="miq-pill">Auditable calculations</span>
          </div>
        </div>
        """
    )


def section(kicker: str, title: str, description: str | None = None) -> None:
    """Render a consistent section header with kicker, title, and subtitle."""
    desc_html = f'<div class="miq-section-desc">{description}</div>' if description else ""
    st.html(
        f"""
        <div class="miq-section-kicker">{kicker}</div>
        <div class="miq-section-title">{title}</div>
        {desc_html}
        """
    )


def chart_header(title: str, subtitle: str | None = None) -> None:
    """Render consistent chart title and subtitle inside a card container."""
    sub_html = f'<div class="miq-chart-sub">{subtitle}</div>' if subtitle else ""
    st.html(f'<div class="miq-chart-title">{title}</div>{sub_html}')


def insight_card(kind: str, heading: str, body: str) -> None:
    """Render a semantic insight card."""
    cls = {
        "good": "miq-insight-good",
        "warn": "miq-insight-warn",
        "risk": "miq-insight-risk",
        "info": "miq-insight-info",
    }.get(kind, "")
    st.html(
        f"""
        <div class="miq-insight {cls}">
          <div class="miq-insight-head">{heading}</div>
          <div class="miq-insight-body">{body}</div>
        </div>
        """
    )


# ---------------------------------------------------------------------------
# ECHARTS ANIMATED CHART BUILDERS (NO PLAY/PAUSE, SMOOTH DATA ANIMATIONS)
# ---------------------------------------------------------------------------

def _base_tooltip(trigger: str = "axis", value_formatter: str | None = None) -> dict[str, Any]:
    tip: dict[str, Any] = {
        "trigger": trigger,
        "backgroundColor": NAVY,
        "borderColor": "#233B66",
        "borderWidth": 1,
        "textStyle": {"color": "#F8FAFC", "fontSize": 12},
        "confine": True,
    }
    if value_formatter:
        tip["valueFormatter"] = value_formatter
    return tip


def render_investment_vs_return(df: pd.DataFrame, key: str) -> None:
    """Grouped bar chart comparing Spend vs Revenue sorted by Revenue descending."""
    if df.empty:
        st.info("No campaign data available for the current selection.")
        return
    ordered = df.sort_values("Revenue", ascending=False).copy()
    campaigns = ordered["Campaign"].astype(str).tolist()
    spend_items = [
        {
            "value": float(row["Spend"]),
            "label": {"formatter": f"₹{float(row['Spend']):,.0f}"},
        }
        for _, row in ordered.iterrows()
    ]
    rev_items = [
        {
            "value": float(row["Revenue"]),
            "label": {"formatter": f"₹{float(row['Revenue']):,.0f}"},
        }
        for _, row in ordered.iterrows()
    ]

    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "tooltip": {
            **_base_tooltip("axis", "₹%,.0f"),
            "axisPointer": {"type": "shadow"},
        },
        "legend": {
            "top": 4,
            "right": 8,
            "icon": "roundRect",
            "itemWidth": 12,
            "itemHeight": 12,
            "textStyle": {"color": INK, "fontSize": 12},
        },
        "grid": {"left": 14, "right": 18, "top": 46, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": campaigns,
            "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
            "axisTick": {"show": False},
            "axisLabel": {
                "color": INK,
                "fontSize": 11,
                "interval": 0,
                "rotate": 16 if len(campaigns) > 4 else 0,
            },
        },
        "yAxis": {
            "type": "value",
            "name": "Amount (₹)",
            "nameTextStyle": {"color": MUTED, "fontSize": 11, "padding": [0, 0, 4, 0]},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {"color": MUTED, "formatter": "₹{value}"},
        },
        "series": [
            {
                "name": "Ad spend",
                "type": "bar",
                "barMaxWidth": 34,
                "barGap": "18%",
                "universalTransition": True,
                "itemStyle": {"color": "#334155", "borderRadius": [6, 6, 0, 0]},
                "label": {
                    "show": True,
                    "position": "top",
                    "color": "#334155",
                    "fontSize": 11,
                    "fontWeight": 600,
                },
                "data": spend_items,
                "tooltip": {"valueFormatter": "₹%,.0f"},
            },
            {
                "name": "Generated revenue",
                "type": "bar",
                "barMaxWidth": 34,
                "universalTransition": True,
                "itemStyle": {"color": BLUE, "borderRadius": [6, 6, 0, 0]},
                "label": {
                    "show": True,
                    "position": "top",
                    "color": BLUE,
                    "fontSize": 11,
                    "fontWeight": 700,
                },
                "data": rev_items,
                "tooltip": {"valueFormatter": "₹%,.0f"},
            },
        ],
    }
    _render_echarts(
        spec,
        height=390,
        key=key,
        alt="Grouped bar chart comparing campaign advertising spend against generated revenue.",
    )


def render_roas_efficiency_bar(
    df: pd.DataFrame,
    category_col: str,
    key: str,
    height: int = 390,
) -> None:
    """Horizontal bar chart of ROAS with 1.0x reference line and semantic coloring."""
    valid = df.dropna(subset=["ROAS"]).sort_values("ROAS", ascending=True).copy()
    if valid.empty:
        st.info("No calculable ROAS values for the current selection.")
        return

    categories = valid[category_col].astype(str).tolist()
    bars = []
    for _, row in valid.iterrows():
        val = round(float(row["ROAS"]), 2)
        color = MINT if val >= 1.5 else (SKY if val >= 1.0 else CORAL)
        bars.append({"value": val, "itemStyle": {"color": color, "borderRadius": [0, 6, 6, 0]}})

    max_roas = max([float(v) for v in valid["ROAS"]] + [1.2])
    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "tooltip": {
            **_base_tooltip("axis", "%.2fx"),
            "axisPointer": {"type": "shadow"},
        },
        "grid": {"left": 10, "right": 56, "top": 28, "bottom": 16, "containLabel": True},
        "xAxis": {
            "type": "value",
            "min": 0,
            "max": round(max_roas * 1.18, 2),
            "name": "ROAS (x)",
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {"color": MUTED, "formatter": "{value}x"},
        },
        "yAxis": {
            "type": "category",
            "data": categories,
            "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
            "axisTick": {"show": False},
            "axisLabel": {"color": INK, "fontSize": 11, "fontWeight": 600},
        },
        "series": [
            {
                "name": "ROAS",
                "type": "bar",
                "barMaxWidth": 28,
                "universalTransition": True,
                "data": bars,
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "{c}x",
                    "color": INK,
                    "fontWeight": 700,
                    "fontSize": 11,
                },
                "markLine": {
                    "symbol": ["none", "none"],
                    "silent": True,
                    "lineStyle": {"color": CORAL, "type": "dashed", "width": 1.6},
                    "label": {
                        "formatter": "1.0x break-even",
                        "position": "insideEndTop",
                        "color": CORAL,
                        "fontWeight": 700,
                        "fontSize": 11,
                    },
                    "data": [{"xAxis": 1.0}],
                },
            }
        ],
    }
    _render_echarts(
        spec,
        height=height,
        key=key,
        alt=f"Horizontal bar chart showing ROAS by {category_col.lower()} against a 1.0x reference line.",
    )


def render_donut_chart(
    df: pd.DataFrame,
    name_col: str,
    value_col: str,
    key: str,
    colors: list[str] | None = None,
    height: int = 310,
    value_format: str = "%,.0f",
    alt: str = "Donut distribution chart.",
) -> None:
    """Donut chart whose slices progressively expand from 0 to actual proportions."""
    if df.empty:
        st.info("No matching records to display.")
        return
    palette = colors or CHART_PALETTE
    data_items = [
        {"name": str(row[name_col]), "value": float(row[value_col])}
        for _, row in df.iterrows()
        if pd.notna(row[value_col])
    ]
    if not data_items:
        st.info("No matching records to display.")
        return
    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "color": palette,
        "tooltip": {
            **_base_tooltip("item", value_format),
            "formatter": "{b}: {c} ({d}%)",
        },
        "legend": {
            "bottom": 0,
            "icon": "circle",
            "itemWidth": 10,
            "itemHeight": 10,
            "textStyle": {"color": INK, "fontSize": 11},
        },
        "series": [
            {
                "name": name_col,
                "type": "pie",
                "radius": ["48%", "74%"],
                "center": ["50%", "44%"],
                "animationType": "expansion",
                "animationDuration": 950,
                "animationEasing": "cubicOut",
                "avoidLabelOverlap": True,
                "itemStyle": {"borderRadius": 6, "borderColor": "#FFFFFF", "borderWidth": 2},
                "label": {
                    "show": True,
                    "formatter": "{b}\n{d}%",
                    "color": INK,
                    "fontSize": 11,
                    "fontWeight": 600,
                },
                "labelLine": {"length": 10, "length2": 8},
                "data": data_items,
            }
        ],
    }
    _render_echarts(spec, height=height, key=key, alt=alt)


def render_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_cols: list[str],
    series_names: list[str] | None = None,
    colors: list[str] | None = None,
    key: str = "bar_chart",
    y_axis_name: str = "",
    y_label_prefix: str = "",
    value_format: str = "%,.0f",
    height: int = 360,
    alt: str = "Bar chart.",
) -> None:
    """Single or grouped bar chart with smooth zero-to-value bar growth."""
    if df.empty:
        st.info("No matching records to display.")
        return
    palette = colors or CHART_PALETTE
    names = series_names or y_cols
    clean_df = df[[x_col, *y_cols]].copy().reset_index(drop=True)
    clean_df[x_col] = clean_df[x_col].astype(str)
    categories = clean_df[x_col].tolist()
    for col in y_cols:
        clean_df[col] = pd.to_numeric(clean_df[col], errors="coerce").fillna(0)

    series = []
    for idx, (col, s_name) in enumerate(zip(y_cols, names)):
        color = palette[idx % len(palette)]
        data_items = [
            {
                "value": float(v),
                "label": {"formatter": f"{y_label_prefix}{float(v):,.0f}"},
            }
            for v in clean_df[col].tolist()
        ]
        series.append(
            {
                "name": s_name,
                "type": "bar",
                "barMaxWidth": 42,
                "universalTransition": True,
                "itemStyle": {"color": color, "borderRadius": [6, 6, 0, 0]},
                "label": {
                    "show": True,
                    "position": "top",
                    "color": INK,
                    "fontSize": 11,
                    "fontWeight": 600,
                },
                "data": data_items,
                "tooltip": {"valueFormatter": value_format},
            }
        )

    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "tooltip": {
            **_base_tooltip("axis", value_format),
            "axisPointer": {"type": "shadow"},
        },
        "legend": {
            "show": len(y_cols) > 1,
            "top": 4,
            "right": 8,
            "icon": "roundRect",
            "textStyle": {"color": INK, "fontSize": 12},
        },
        "grid": {"left": 14, "right": 18, "top": 44 if len(y_cols) > 1 else 28, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": categories,
            "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
            "axisTick": {"show": False},
            "axisLabel": {
                "color": INK,
                "fontSize": 11,
                "interval": 0,
                "rotate": 16 if len(categories) > 4 else 0,
            },
        },
        "yAxis": {
            "type": "value",
            "name": y_axis_name,
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {
                "color": MUTED,
                "formatter": f"{y_label_prefix}{{value}}" if y_label_prefix else "{value}",
            },
        },
        "series": series,
    }
    _render_echarts(spec, height=height, key=key, alt=alt)


def render_line_chart(
    df: pd.DataFrame,
    x_col: str,
    y_cols: list[str],
    series_names: list[str],
    colors: list[str] | None = None,
    key: str = "line_chart",
    y_axis_name: str = "",
    y_label_prefix: str = "",
    value_format: str = "%,.0f",
    area_fill: bool = True,
    height: int = 340,
    alt: str = "Line trend chart.",
) -> None:
    """Line chart that progressively draws from the starting point to the final point."""
    if df.empty:
        st.info("No dated records available for the current selection.")
        return
    palette = colors or CHART_PALETTE
    clean_df = df[[x_col, *y_cols]].copy().reset_index(drop=True)
    categories = clean_df[x_col].astype(str).tolist()

    series = []
    for idx, (col, s_name) in enumerate(zip(y_cols, series_names)):
        color = palette[idx % len(palette)]
        vals = [float(v) for v in pd.to_numeric(clean_df[col], errors="coerce").fillna(0).tolist()]
        s_cfg: dict[str, Any] = {
            "name": s_name,
            "type": "line",
            "smooth": 0.25,
            "symbol": "circle",
            "symbolSize": 8,
            "lineStyle": {"width": 3, "color": color},
            "itemStyle": {"color": color, "borderColor": "#FFFFFF", "borderWidth": 2},
            "animationDuration": 1200,
            "animationEasing": "cubicInOut",
            "universalTransition": True,
            "data": vals,
            "tooltip": {"valueFormatter": value_format},
        }
        if area_fill:
            s_cfg["areaStyle"] = {"color": color, "opacity": 0.08}
        series.append(s_cfg)

    spec = {
        "animation": True,
        "animationDuration": 1200,
        "animationEasing": "cubicInOut",
        "tooltip": _base_tooltip("axis", value_format),
        "legend": {
            "top": 4,
            "right": 8,
            "textStyle": {"color": INK, "fontSize": 12},
        },
        "grid": {"left": 14, "right": 20, "top": 44, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "data": categories,
            "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
            "axisLabel": {"color": INK, "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "name": y_axis_name,
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {
                "color": MUTED,
                "formatter": f"{y_label_prefix}{{value}}" if y_label_prefix else "{value}",
            },
        },
        "series": series,
    }
    _render_echarts(spec, height=height, key=key, alt=alt)


def render_funnel_chart(
    stages: list[str],
    values: list[float],
    key: str,
    height: int = 360,
) -> None:
    """Horizontal proportional bar/funnel visualization with clear readability across scales."""
    # ECharts funnel scales nicely when using visual widths or explicit sorted stages.
    # For 45,000 impressions vs 2,250 clicks vs 7 orders, a native funnel with minSize=18%
    # keeps every stage legible while showing exact recorded counts in labels & tooltips.
    funnel_data = [
        {"name": stage, "value": float(val)}
        for stage, val in zip(stages, values)
    ]
    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "color": [BLUE, SKY, MINT],
        "tooltip": {
            **_base_tooltip("item", "%,.0f"),
            "formatter": "{b}: {c}",
        },
        "series": [
            {
                "name": "Campaign funnel",
                "type": "funnel",
                "left": "12%",
                "top": 20,
                "bottom": 20,
                "width": "76%",
                "min": 0,
                "max": max(values) if values and max(values) > 0 else 1,
                "minSize": "18%",
                "maxSize": "100%",
                "sort": "none",
                "gap": 4,
                "label": {
                    "show": True,
                    "position": "inside",
                    "formatter": "{b}: {c}",
                    "color": "#FFFFFF",
                    "fontWeight": 700,
                    "fontSize": 13,
                    "textShadowColor": "rgba(11,21,48,0.45)",
                    "textShadowBlur": 4,
                },
                "itemStyle": {"borderColor": "#FFFFFF", "borderWidth": 2},
                "data": funnel_data,
            }
        ],
    }
    _render_echarts(
        spec,
        height=height,
        key=key,
        alt="Campaign funnel showing impressions, ad clicks, and reported orders.",
    )


def render_efficiency_scatter(df: pd.DataFrame, key: str, height: int = 410) -> None:
    """Bubble scatter chart of CTR (%) vs ROAS (x), sized by Spend and colored by Platform."""
    valid = df.dropna(subset=["CTR", "ROAS", "Spend"]).copy()
    if valid.empty:
        st.info("No campaign data available for the efficiency matrix.")
        return

    platform_colors = {
        "Google Ads": BLUE,
        "Facebook Ads": SKY,
        "Instagram Ads": CORAL,
    }
    max_spend = float(valid["Spend"].max()) if not valid.empty else 1.0
    max_spend = max(max_spend, 1.0)

    series = []
    for idx, (platform, grp) in enumerate(valid.groupby("Platform")):
        color = platform_colors.get(str(platform), CHART_PALETTE[idx % len(CHART_PALETTE)])
        pts = []
        for _, row in grp.iterrows():
            spend_val = float(row["Spend"])
            bubble = 18 + 30 * math.sqrt(spend_val / max_spend)
            pts.append(
                {
                    "name": str(row["Campaign"]),
                    "value": [
                        round(float(row["CTR"]), 2),
                        round(float(row["ROAS"]), 2),
                        spend_val,
                        float(row["Revenue"]),
                    ],
                    "symbolSize": round(bubble, 1),
                }
            )
        series_cfg: dict[str, Any] = {
            "name": str(platform),
            "type": "scatter",
            "dimensions": ["CTR", "ROAS", "Spend", "Revenue"],
            "data": pts,
            "itemStyle": {"color": color, "opacity": 0.88, "borderColor": "#FFFFFF", "borderWidth": 2},
            "label": {
                "show": True,
                "formatter": "{b}",
                "position": "top",
                "color": INK,
                "fontSize": 11,
                "fontWeight": 600,
            },
        }
        if idx == 0:
            series_cfg["markLine"] = {
                "symbol": ["none", "none"],
                "silent": True,
                "lineStyle": {"color": CORAL, "type": "dashed", "width": 1.5},
                "label": {"formatter": "1.0x ROAS", "color": CORAL, "fontWeight": 700},
                "data": [{"yAxis": 1.0}],
            }
        series.append(series_cfg)

    ctrs = valid["CTR"].astype(float).tolist()
    min_ctr = max(0.0, min(ctrs) - 1.0)
    max_ctr = max(ctrs) + 1.0

    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "tooltip": {
            **_base_tooltip("item"),
            "formatter": "{a} · {b}<br/>CTR: {@CTR}% | ROAS: {@ROAS}x<br/>Spend: ₹{@Spend} | Revenue: ₹{@Revenue}",
        },
        "legend": {
            "top": 4,
            "right": 8,
            "textStyle": {"color": INK, "fontSize": 12},
        },
        "grid": {"left": 18, "right": 26, "top": 46, "bottom": 18, "containLabel": True},
        "xAxis": {
            "type": "value",
            "name": "CTR (%)",
            "min": round(min_ctr, 1),
            "max": round(max_ctr, 1),
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {"color": MUTED, "formatter": "{value}%"},
        },
        "yAxis": {
            "type": "value",
            "name": "ROAS (x)",
            "min": 0,
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {"color": MUTED, "formatter": "{value}x"},
        },
        "series": series,
    }
    _render_echarts(
        spec,
        height=height,
        key=key,
        alt="Scatter bubble chart comparing campaign CTR against ROAS, sized by spend and colored by platform.",
    )


def render_waterfall_bridge(gross: float, refund_total: float, net: float, key: str, height: int = 360) -> None:
    """Gross-to-net revenue bridge using transparent base + positive/negative/total bars."""
    # Step 1: Gross starts at 0 -> gross
    # Step 2: Refunds drops from gross -> net (base = net, height = refund_total)
    # Step 3: Net starts at 0 -> net
    base = [0.0, float(net), 0.0]
    pos_or_total = [
        {"value": float(gross), "itemStyle": {"color": MINT, "borderRadius": [6, 6, 0, 0]}, "label": {"formatter": f"₹{gross:,.0f}"}},
        {"value": 0, "label": {"show": False}},
        {"value": float(net), "itemStyle": {"color": BLUE, "borderRadius": [6, 6, 0, 0]}, "label": {"formatter": f"₹{net:,.0f}"}},
    ]
    neg = [
        {"value": 0, "label": {"show": False}},
        {"value": float(refund_total), "itemStyle": {"color": CORAL, "borderRadius": [6, 6, 0, 0]}, "label": {"formatter": f"-₹{refund_total:,.0f}"}},
        {"value": 0, "label": {"show": False}},
    ]
    spec = {
        "animation": True,
        "animationDuration": 950,
        "animationEasing": "cubicOut",
        "tooltip": {
            **_base_tooltip("axis", "₹%,.0f"),
            "axisPointer": {"type": "shadow"},
        },
        "legend": {
            "top": 4,
            "right": 8,
            "data": ["Additions / Net", "Refunds"],
            "textStyle": {"color": INK, "fontSize": 12},
        },
        "grid": {"left": 14, "right": 18, "top": 44, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": ["Gross order value", "Refunds", "Net order revenue"],
            "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
            "axisTick": {"show": False},
            "axisLabel": {"color": INK, "fontSize": 11, "fontWeight": 600},
        },
        "yAxis": {
            "type": "value",
            "name": "Amount (₹)",
            "nameTextStyle": {"color": MUTED, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
            "axisLabel": {"color": MUTED, "formatter": "₹{value}"},
        },
        "series": [
            {
                "name": "Base",
                "type": "bar",
                "stack": "Total",
                "silent": True,
                "itemStyle": {"borderColor": "transparent", "color": "transparent"},
                "emphasis": {"itemStyle": {"borderColor": "transparent", "color": "transparent"}},
                "tooltip": {"show": False},
                "data": base,
            },
            {
                "name": "Additions / Net",
                "type": "bar",
                "stack": "Total",
                "barMaxWidth": 52,
                "label": {"show": True, "position": "top", "color": INK, "fontWeight": 700},
                "data": pos_or_total,
                "tooltip": {"valueFormatter": "₹%,.0f"},
            },
            {
                "name": "Refunds",
                "type": "bar",
                "stack": "Total",
                "barMaxWidth": 52,
                "itemStyle": {"color": CORAL},
                "label": {"show": True, "position": "top", "formatter": "-{c}", "color": CORAL, "fontWeight": 700},
                "data": neg,
                "tooltip": {"valueFormatter": "₹%,.0f"},
            },
        ],
    }
    _render_echarts(
        spec,
        height=height,
        key=key,
        alt="Waterfall chart bridging gross order value minus refunds to net order revenue.",
    )
