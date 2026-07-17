import { createContext, useContext, useState, useEffect, useRef, useCallback } from 'react';
import type { ReactNode } from 'react';
import { api } from './api/client';

interface EvalState {
  status: string; progress: number; totalSamples: number; currentSample: number;
  currentQuestion: string; currentDb: string; currentStep: string; currentStepNum: number;
  provider: string; modelName: string; elapsedSeconds: number;
  error: string | null; lastError: any; result: any;
}

interface EvalContextType {
  evalState: EvalState;
  startEval: (params: any) => Promise<void>;
  pauseEval: () => Promise<void>;
  resumeEval: () => Promise<void>;
  cancelEval: () => Promise<void>;
  clearError: () => Promise<void>;
  resetEval: () => Promise<void>;
}

const defaultState: EvalState = {
  status: 'idle', progress: 0, totalSamples: 0, currentSample: 0,
  currentQuestion: '', currentDb: '', currentStep: '', currentStepNum: 0,
  provider: '', modelName: '', elapsedSeconds: 0, error: null, lastError: null, result: null,
};

const EvalContext = createContext<EvalContextType | null>(null);

export function EvalProvider({ children }: { children: ReactNode }) {
  const [evalState, setEvalState] = useState<EvalState>(defaultState);
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollingRef.current) { clearInterval(pollingRef.current); pollingRef.current = null; }
  }, []);

  const updateFromData = useCallback((data: any) => {
    setEvalState(prev => ({
      ...prev, status: data.status, progress: data.progress,
      totalSamples: data.total_samples, currentSample: data.current_sample,
      currentQuestion: data.current_question, currentDb: data.current_db,
      currentStep: data.current_step || '', currentStepNum: data.current_step_num || 0,
      provider: data.provider || '', modelName: data.model_name || '',
      elapsedSeconds: data.elapsed_seconds, error: data.error, lastError: data.last_error,
    }));
  }, []);

  const pollProgress = useCallback(async () => {
    try {
      const data = await api.getEvalProgress();
      updateFromData(data);
      if (data.status === 'completed' && data.has_result) {
        try { const result = await api.getLatestResult(); setEvalState(prev => ({ ...prev, result })); } catch {}
        stopPolling();
      } else if (data.status === 'failed' || data.status === 'cancelled') { stopPolling(); }
    } catch {}
  }, [updateFromData, stopPolling]);

  const startPolling = useCallback(() => {
    stopPolling();
    pollingRef.current = setInterval(pollProgress, 1200);
  }, [pollProgress, stopPolling]);

  useEffect(() => {
    const onVisible = async () => {
      if (document.visibilityState !== 'visible') return;
      try {
        const data = await api.getEvalProgress();
        const active = ['running', 'paused', 'pausing', 'cancelling'].includes(data.status);
        updateFromData(data);
        if (active) startPolling(); else stopPolling();
      } catch {}
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [startPolling, stopPolling, updateFromData]);

  useEffect(() => {
    api.getEvalProgress().then(data => {
      if (['running', 'paused', 'pausing', 'cancelling'].includes(data.status)) {
        updateFromData(data); startPolling();
      } else if (data.status === 'completed' && data.has_result) {
        api.getLatestResult().then(result => {
          setEvalState(prev => ({ ...prev, status: 'completed', result, progress: 100 }));
        }).catch(() => {});
      }
    }).catch(() => {});
    return () => stopPolling();
  }, [startPolling, stopPolling, updateFromData]);

  const startEval = async (params: any) => {
    setEvalState({ ...defaultState, status: 'running' });
    await api.startEvaluation(params);
    startPolling();
  };
  const pauseEval = async () => { await api.pauseEvaluation(); setEvalState(prev => ({ ...prev, status: 'pausing' })); };
  const resumeEval = async () => { await api.resumeEvaluation(); setEvalState(prev => ({ ...prev, status: 'running', lastError: null })); startPolling(); };
  const cancelEval = async () => { try { await api.cancelEvaluation(); } catch {} setEvalState(prev => ({ ...prev, status: 'cancelling' })); startPolling(); };
  const clearError = async () => { try { await api.clearEvalError(); } catch {} setEvalState(prev => ({ ...prev, lastError: null })); };
  const resetEval = async () => {
    stopPolling();
    try { await api.resetEvaluation(); } catch {}
    setEvalState(defaultState);
  };

  return (
    <EvalContext.Provider value={{ evalState, startEval, pauseEval, resumeEval, cancelEval, clearError, resetEval }}>
      {children}
    </EvalContext.Provider>
  );
}

export function useEval() {
  const ctx = useContext(EvalContext);
  if (!ctx) throw new Error('useEval must be used within EvalProvider');
  return ctx;
}
