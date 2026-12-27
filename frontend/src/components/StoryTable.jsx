import { useState, useEffect } from 'react'
import { loadStories, loadOutlets } from '../api'
import { formatOutletName } from '../utils'

function DivergenceBar({ score }) {
  const pct = Math.min((score / 10) * 100, 100)
  const color =
    score >= 7 ? '#ef4444' :
    score >= 5 ? '#f59e0b' :
                 '#6366f1'

  const label =
    score >= 7 ? 'High' :
    score >= 5 ? 'Medium' :
                 'Low'

  return (
    <div style={{ minWidth: 160, paddingRight: 12 }}>
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        marginBottom: 6,
      }}>
        <span style={{ fontSize: '0.68rem', color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
          Divergence
        </span>
        <span style={{ fontSize: '0.82rem', fontWeight: 700, color }}>
          {label} — {score?.toFixed(1)} / 10
        </span>
      </div>
      <div style={{
        width: '100%',
        height: 6,
        background: 'var(--border)',
        borderRadius: 999,
        overflow: 'hidden',
      }}>
        <div style={{
          width: `${pct}%`,
          height: '100%',
          background: color,
          borderRadius: 999,
          transition: 'width 0.4s ease',
        }} />
      </div>
    </div>
  )
}

export default function StoryTable() {
  const [stories, setStories] = useState([])
  const [outletLeans, setOutletLeans] = useState({})

  useEffect(() => {
    const stopStories = loadStories(setStories)
    const stopOutlets = loadOutlets(outlets => {
      setOutletLeans(Object.fromEntries(outlets.map(o => [o.outlet, o.lean_label])))
    })
    return () => { stopStories(); stopOutlets() }
  }, [])

  if (!stories.length) return (
    <div className="empty">
      No story was covered by three or more outlets in the latest run.
    </div>
  )

  return (
    <div>
      {stories.slice(0, 12).map(story => (
        <div key={story.cluster_id} className="story-row">
          <div>
            <div className="story-headline">{story.headline || story.label}</div>
            <div className="story-meta">
              {story.outlet_tags.slice(0, 6).map(tag => (
                <span key={tag} className={`outlet-tag ${outletLeans[tag] || 'neutral'}`}>
                  {formatOutletName(tag)}
                </span>
              ))}
            </div>
          </div>
          <DivergenceBar score={story.divergence_score ?? 0} />
        </div>
      ))}
    </div>
  )
}
