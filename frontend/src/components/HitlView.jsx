import React from 'react';
import { Edit, Layers, CheckCircle } from 'lucide-react';

const HitlView = ({ scenes, setScenes, resumeGeneration }) => (
  <div className="glass-panel rounded-3xl p-10 animate-fade-in-up">
    <div className="flex items-center gap-3 mb-4">
      <Edit className="text-yellow-400" size={28} />
      <h2 className="text-3xl font-semibold text-white tracking-tight">Human-in-the-Loop Review</h2>
    </div>
    <p className="text-gray-300 mb-8 text-lg">Agents have generated the script. Please review and modify before proceeding to asset generation.</p>
    
    <div className="space-y-6 max-h-[50vh] overflow-y-auto pr-4 mb-8">
      {scenes.map((scene, idx) => (
        <div key={idx} className="bg-white/5 p-6 rounded-2xl border border-white/10 hover:border-purple-500/50 transition-colors duration-300 space-y-4">
          <div className="flex justify-between items-center">
            <div className="font-bold text-lg text-purple-300 flex items-center gap-2">
              <Layers size={18} /> Scene {scene.scene_index}
            </div>
            <div className="text-xs bg-black/50 px-3 py-1 rounded-full text-gray-400">
              {scene.start_time_seconds}s - {scene.end_time_seconds}s
            </div>
          </div>
          
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-2 uppercase tracking-wide">Voiceover Script</label>
            <textarea 
              value={scene.voiceover_script}
              onChange={e => {
                const newScenes = [...scenes];
                newScenes[idx].voiceover_script = e.target.value;
                setScenes(newScenes);
              }}
              className="glass-input w-full rounded-xl p-4 text-sm resize-none h-24"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-2 uppercase tracking-wide">Visual Generation Prompt (SDXL)</label>
            <input 
              type="text"
              value={scene.visual_generation_prompt}
              onChange={e => {
                const newScenes = [...scenes];
                newScenes[idx].visual_generation_prompt = e.target.value;
                setScenes(newScenes);
              }}
              className="glass-input w-full rounded-xl p-4 text-sm"
            />
          </div>
        </div>
      ))}
    </div>

    <button 
      onClick={resumeGeneration} 
      className="w-full bg-gradient-to-r from-green-500 to-emerald-600 hover:from-green-400 hover:to-emerald-500 text-white font-bold py-5 rounded-2xl flex items-center justify-center gap-3 transition-all duration-300 shadow-[0_0_30px_rgba(16,185,129,0.3)] hover:shadow-[0_0_50px_rgba(16,185,129,0.5)] transform hover:-translate-y-1"
    >
      <CheckCircle size={24} /> 
      <span className="text-lg tracking-wide">Approve & Generate Assets</span>
    </button>
  </div>
);

export default HitlView;
