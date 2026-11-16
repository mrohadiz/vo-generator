import { useEffect, useState } from 'react';
import { Button, StatusChip } from '@fieldnote-ui/ui';
import { api } from '../api';
import type { StyleRecommendation, StyleRenderJob } from '../types';
import { Card, Notice } from './ui';

/** Still satu gaya; bila gagal dimuat, tampilkan catatan kecil alih-alih gambar rusak. */
function Thumb({ slug, name }: { slug: string; name: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <div
        className="flex items-center justify-center border border-fn-border bg-fn-surface-sunken"
        style={{ aspectRatio: '16 / 9', width: '100%', borderRadius: 'var(--fn-radius-sm)' }}
      >
        <span className="fn-meta">Contoh visual belum tersedia</span>
      </div>
    );
  }
  return (
    <img
      src={api.styleThumb(slug)}
      alt={`Contoh visual gaya ${name}`}
      loading="lazy"
      onError={() => setFailed(true)}
      style={{
        display: 'block',
        width: '100%',
        aspectRatio: '16 / 9',
        objectFit: 'cover',
        borderRadius: 'var(--fn-radius-sm)',
        border: '1px solid var(--fn-border)',
        background: 'var(--fn-surface-sunken)',
      }}
    />
  );
}

/** Panel rekomendasi gaya visual Lemo-Opuscar: analisa narasi lalu pilih gaya yang paling cocok. */
export function StylePanel({
  rec,
  loading,
  error,
  disabled,
  onRecommend,
}: {
  rec: StyleRecommendation | null;
  loading: boolean;
  error: string | null;
  disabled: boolean;
  onRecommend: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const [render, setRender] = useState<StyleRenderJob | null>(null);
  const [renderError, setRenderError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  // Rekomendasi baru mengembalikan pilihan ke gaya utama dan membuang pratinjau lama.
  useEffect(() => {
    setSelected(rec?.pick ?? null);
    setRender(null);
    setRenderError(null);
    setCopied(false);
  }, [rec]);

  function choose(slug: string) {
    setSelected(slug);
    setRender(null);
    setRenderError(null);
    setCopied(false);
  }

  // Pantau job render selama masih berjalan; berhenti sendiri saat selesai atau gagal.
  useEffect(() => {
    if (!render || render.status === 'done' || render.status === 'error') return;
    const id = render.id;
    const timer = window.setTimeout(async () => {
      try {
        const r = await api.styleRenderStatus(id);
        setRender(r.job);
      } catch (e) {
        setRenderError(e instanceof Error ? e.message : 'Status render gagal dibaca.');
      }
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [render]);

  async function renderPreview() {
    if (!pick) return;
    setRenderError(null);
    try {
      const r = await api.renderStyle(pick.slug);
      setRender(r.job);
    } catch (e) {
      setRenderError(e instanceof Error ? e.message : 'Render pratinjau gagal dimulai.');
    }
  }

  async function copySlug() {
    if (!pick) return;
    try {
      await navigator.clipboard.writeText(pick.slug);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  const pick =
    rec?.recommended.find((r) => r.slug === selected) ?? rec?.recommended[0] ?? null;
  const autoPicked = rec?.model === 'tanpa-ai';
  const active = render && pick && render.slug === pick.slug ? render : null;
  const rendering = active?.status === 'queued' || active?.status === 'running';

  return (
    <Card
      id="style-panel"
      title="Rekomendasi gaya visual"
      actions={
        <Button
          variant={rec ? 'ghost' : 'secondary'}
          size="sm"
          onClick={onRecommend}
          disabled={loading || disabled}
        >
          {loading ? 'Menganalisis…' : rec ? 'Analisis ulang' : 'Analisa naskah'}
        </Button>
      }
    >
      {error ? <Notice tone="danger">{error}</Notice> : null}

      {!rec && !loading ? (
        <p className="text-sm text-fn-text-secondary" style={{ margin: 0 }}>
          AI membaca naskah, mengenali subjek dan cara ia menjelaskan, lalu memilih satu gaya Lemo-Opuscar
          beserta dua cadangan — dipilih dari katalog gaya yang benar-benar terpasang, bukan dikarang.
          {disabled ? ' Isi naskah dulu untuk memakai fitur ini.' : ''}
        </p>
      ) : null}

      {rec && pick ? (
        <div className="fn-stack" style={{ gap: 'var(--fn-space-3)' }}>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <StatusChip tone={autoPicked ? 'caution' : 'info'}>
              {autoPicked ? 'Aturan kata kunci' : 'Analisis AI'}
            </StatusChip>
            <span className="fn-meta">
              {rec.structure || 'struktur tak dikenali'} · {rec.tone || 'nada netral'}
            </span>
            <span className="fn-meta">
              data: {rec.has_data ? 'ada' : 'tidak'} · lompatan skala: {rec.scale_jumps ? 'ya' : 'tidak'}
            </span>
          </div>

          <div className="rounded-[var(--fn-radius-sm)] border border-fn-border bg-fn-surface-sunken p-3">
            <Thumb slug={pick.slug} name={pick.name} />
            <div className="mt-3 flex flex-wrap items-baseline justify-between gap-2">
              <div>
                <p className="fn-kicker" style={{ marginBottom: 2 }}>
                  Gaya dipilih
                </p>
                <p
                  style={{
                    fontFamily: 'var(--fn-font-display)',
                    fontSize: 'var(--fn-text-xl)',
                    margin: 0,
                    lineHeight: 1.2,
                  }}
                >
                  {pick.name}
                </p>
                <p className="fn-meta" style={{ marginTop: 2 }}>
                  <code>{pick.slug}</code>
                  {pick.category ? ` · ${pick.category}` : ''} · kecocokan {pick.fit}/100
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={() => void copySlug()}>
                {copied ? 'Tersalin' : 'Salin slug'}
              </Button>
            </div>

            <p className="mt-3 text-sm text-fn-text-secondary" style={{ marginBottom: 0 }}>
              {pick.why}
            </p>
            {pick.risk ? (
              <p className="fn-meta" style={{ margin: 'var(--fn-space-2) 0 0' }}>
                Risiko: {pick.risk}
              </p>
            ) : null}

            <div className="mt-3" style={{ borderTop: '1px solid var(--fn-border)', paddingTop: 'var(--fn-space-3)' }}>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                <Button variant="secondary" size="sm" onClick={() => void renderPreview()} disabled={rendering}>
                  {rendering ? 'Merender…' : active?.status === 'done' ? 'Render ulang' : 'Render pratinjau'}
                </Button>
                <span className="fn-meta">
                  Render komposisi pratinjau gaya ini (video tanpa audio). Hanya gaya yang sudah punya komposisi di repo yang bisa dirender.
                </span>
              </div>

              {renderError ? (
                <p className="fn-meta" style={{ margin: 'var(--fn-space-2) 0 0', color: 'var(--fn-color-danger)' }}>
                  {renderError}
                </p>
              ) : null}

              {active && active.status !== 'error' ? (
                <div className="mt-3">
                  {active.status === 'done' && active.url ? (
                    <video
                      src={active.url}
                      controls
                      playsInline
                      style={{
                        display: 'block',
                        margin: '0 auto',
                        width: 'auto',
                        maxWidth: '100%',
                        maxHeight: '32rem',
                        aspectRatio: active.size ? active.size.replace('x', ' / ') : '16 / 9',
                        borderRadius: 'var(--fn-radius-sm)',
                        border: '1px solid var(--fn-border)',
                        background: '#000',
                      }}
                    />
                  ) : (
                    <div role="progressbar" aria-label="Kemajuan render pratinjau" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(active.progress * 100)} className="fn-progress">
                      <span style={{ width: `${Math.round(active.progress * 100)}%` }} />
                    </div>
                  )}
                  <p className="fn-meta" style={{ margin: 'var(--fn-space-2) 0 0' }}>
                    {active.message}
                    {active.elapsed ? ` · ${Math.round(active.elapsed)} dtk` : ''}
                  </p>
                </div>
              ) : null}

              {active?.status === 'error' ? (
                <p className="fn-meta" style={{ margin: 'var(--fn-space-2) 0 0', color: 'var(--fn-color-danger)' }}>
                  {active.message}
                </p>
              ) : null}
            </div>
          </div>

          {rec.analysis ? (
            <p className="text-sm text-fn-text-secondary" style={{ margin: 0 }}>
              {rec.analysis}
            </p>
          ) : null}

          {rec.entities.length > 0 ? (
            <div className="fn-row" style={{ gap: 'var(--fn-space-1-5)' }}>
              <span className="fn-kicker">Entitas wajib tampil</span>
              {rec.entities.map((e) => (
                <span key={e} className="fn-tag">
                  {e}
                </span>
              ))}
            </div>
          ) : null}

          {rec.recommended.length > 1 ? (
            <div>
              <p className="fn-kicker" style={{ marginBottom: 'var(--fn-space-2)' }}>
                Gaya lain
              </p>
              <div className="fn-stack" style={{ gap: 'var(--fn-space-2)' }}>
                {rec.recommended
                  .filter((alt) => alt.slug !== pick.slug)
                  .map((alt) => (
                    <div
                      key={alt.slug}
                      className="flex flex-wrap items-start gap-3 rounded-[var(--fn-radius-sm)] border border-fn-border p-2"
                    >
                      <div style={{ width: '7rem', flex: '0 0 auto' }}>
                        <Thumb slug={alt.slug} name={alt.name} />
                      </div>
                      <div style={{ flex: '1 1 12rem', minWidth: '10rem' }}>
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <span style={{ fontWeight: 'var(--fn-weight-medium)' }}>{alt.name}</span>
                          <span className="fn-meta">
                            <code>{alt.slug}</code> · {alt.fit}/100
                          </span>
                        </div>
                        <p className="fn-meta" style={{ margin: '2px 0 0' }}>
                          {alt.why}
                        </p>
                        <div className="mt-2">
                          <Button variant="secondary" size="sm" onClick={() => choose(alt.slug)}>
                            Pilih gaya ini
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          ) : null}

          <p className="fn-meta" style={{ margin: 0 }}>
            {autoPicked ? 'Pemilihan tanpa AI.' : `Model: ${rec.model}.`} Katalog: {rec.catalog.count} gaya
            di {rec.catalog.lib}. Gaya terpilih dipakai sebagai dasar scaffold proyek Lemo saat render.
          </p>
        </div>
      ) : null}
    </Card>
  );
}
