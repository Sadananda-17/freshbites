import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, getPlayerToken, setPlayerToken } from '../api/client';

const ArcadeContext = createContext(null);

export function ArcadeProvider({ children }) {
  const [config, setConfig] = useState(null);
  const [playerData, setPlayerData] = useState(null);
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [loadingPlayer, setLoadingPlayer] = useState(Boolean(getPlayerToken()));

  const refreshConfig = useCallback(async () => {
    try {
      const data = await apiFetch('/config/public/');
      setConfig(data);
    } catch {
      // Keep previous config if offline briefly
    } finally {
      setLoadingConfig(false);
    }
  }, []);

  const refreshPlayer = useCallback(async () => {
    const token = getPlayerToken();
    if (!token) {
      setPlayerData(null);
      setLoadingPlayer(false);
      return null;
    }
    try {
      const data = await apiFetch('/players/me/', { auth: 'player' });
      setPlayerData(data);
      return data;
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        setPlayerToken('');
        setPlayerData(null);
      }
      return null;
    } finally {
      setLoadingPlayer(false);
    }
  }, []);

  useEffect(() => {
    refreshConfig();
    refreshPlayer();
  }, [refreshConfig, refreshPlayer]);

  const signInWithPayload = useCallback((payload) => {
    if (payload.player_token) {
      setPlayerToken(payload.player_token);
    }
    setPlayerData(payload);
  }, []);

  const signOutPlayer = useCallback(() => {
    setPlayerToken('');
    setPlayerData(null);
  }, []);

  return (
    <ArcadeContext.Provider
      value={{
        config,
        playerData,
        loadingConfig,
        loadingPlayer,
        refreshConfig,
        refreshPlayer,
        signInWithPayload,
        signOutPlayer,
      }}
    >
      {children}
    </ArcadeContext.Provider>
  );
}

export function useArcade() {
  const ctx = useContext(ArcadeContext);
  if (!ctx) throw new Error('useArcade must be used inside ArcadeProvider');
  return ctx;
}

