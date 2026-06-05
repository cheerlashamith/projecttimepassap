import React from 'react';
import { Sparkles, Play } from 'lucide-react';

const InputView = ({ mode, setMode, url, setUrl, duration, setDuration, style, setStyle, startGeneration }) => (
  <div className="glass-panel rounded-3xl p-10 animate-fade-in-up">
    <div className="flex items-center gap-3 mb-8">
      <Sparkles className="text-purple-400" size={28} />
      <h2 className="text-3xl font-semibold text-white tracking-tight">Create New Video</h2>
    </div>
    
    <div className="space-y-8">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div>
          <label className="block text-sm font-medium mb-3 text-purple-200 tracking-wide uppercase">Generation Mode</label>
          <select value={mode} onChange={e => setMode(e.target.value)} className="glass-input w-full rounded-xl p-4 appearance-none cursor-pointer">
            <option value="autonomous" className="bg-gray-900">Autonomous Viral AI</option>
            <option value="youtube" className="bg-gray-900">YouTube Script Extraction</option>
          </select>
        </div>
      </div>

      {mode === 'youtube' && (
        <div className="group">
          <label className="block text-sm font-medium mb-3 text-purple-200 tracking-wide uppercase">Source URLs (For AI Synthesis)</label>
          <textarea 
            value={url} 
            onChange={e => setUrl(e.target.value)} 
            className="glass-input w-full rounded-xl p-5 h-40 resize-none font-mono text-sm" 
            placeholder="Paste YouTube URLs here (one per line)&#10;https://youtube.com/watch?v=...&#10;https://youtube.com/watch?v=..." 
          />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div>
          <label className="block text-sm font-medium mb-3 text-purple-200 tracking-wide uppercase">Target Duration</label>
          <select value={duration} onChange={e => setDuration(parseInt(e.target.value))} className="glass-input w-full rounded-xl p-4 appearance-none cursor-pointer">
            <option value={30} className="bg-gray-900">30 Seconds (Shorts)</option>
            <option value={60} className="bg-gray-900">60 Seconds (TikTok/Reels)</option>
            <option value={120} className="bg-gray-900">120 Seconds (Extended)</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium mb-3 text-purple-200 tracking-wide uppercase">Creative Style</label>
          <select value={style} onChange={e => setStyle(e.target.value)} className="glass-input w-full rounded-xl p-4 appearance-none cursor-pointer">
            <option value="comedic" className="bg-gray-900">Comedic / Humorous</option>
            <option value="educational" className="bg-gray-900">Educational / Deep Dive</option>
            <option value="thriller" className="bg-gray-900">Thriller / Suspenseful</option>
            <option value="cinematic" className="bg-gray-900">Cinematic / Epic</option>
          </select>
        </div>
      </div>

      <button 
        onClick={startGeneration} 
        disabled={mode === 'youtube' && !url.trim()} 
        className="w-full mt-4 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-500 hover:to-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-5 rounded-2xl flex items-center justify-center gap-3 transition-all duration-300 shadow-[0_0_40px_rgba(139,92,246,0.3)] hover:shadow-[0_0_60px_rgba(139,92,246,0.5)] transform hover:-translate-y-1"
      >
        <Play fill="currentColor" size={24} /> 
        <span className="text-lg tracking-wide">Initialize Agents</span>
      </button>
    </div>
  </div>
);

export default InputView;
