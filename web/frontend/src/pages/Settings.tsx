import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';
const SETTINGS_PASSWORD = 'gettingNosy';

interface AutoPredict {
  enabled: boolean;
}

type Tab = 'general' | 'dev';

const SettingsPage: React.FC = () => {
  const navigate = useNavigate();
  const [unlocked, setUnlocked] = useState(false);
  const [passwordInput, setPasswordInput] = useState('');
  const [passwordError, setPasswordError] = useState(false);
  const [activeTab, setActiveTab] = useState<Tab>('general');
  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState<'success' | 'error'>('success');
  const [serverUrl, setServerUrl] = useState('');
  const [volume, setVolume] = useState(100);
  const [autoPredict, setAutoPredict] = useState<AutoPredict>({ enabled: false });
  const [savingAutoPredict, setSavingAutoPredict] = useState(false);

  useEffect(() => {
    // Check if already unlocked this session
    if (sessionStorage.getItem('settings_unlocked') === '1') {
      setUnlocked(true);
    }
  }, []);

  useEffect(() => {
    if (unlocked) {
      fetchServerUrl();
      fetchVolume();
      fetchAutoPredict();
    }
  }, [unlocked]);

  const handleUnlock = () => {
    if (passwordInput === SETTINGS_PASSWORD) {
      setUnlocked(true);
      setPasswordError(false);
      sessionStorage.setItem('settings_unlocked', '1');
    } else {
      setPasswordError(true);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleUnlock();
  };

  const fetchVolume = async () => {
    try {
      const response = await axios.get(`${API_URL}/volume`);
      setVolume(response.data.volume);
    } catch (error) {
      console.error('Failed to fetch volume:', error);
    }
  };

  const changeVolume = async (newVolume: number) => {
    setVolume(newVolume);
    try {
      await axios.post(`${API_URL}/volume`, { volume: newVolume });
    } catch (error) {
      console.error('Failed to set volume:', error);
    }
  };

  const fetchAutoPredict = async () => {
    try {
      const response = await axios.get(`${API_URL}/settings/auto-predict`);
      setAutoPredict(response.data);
    } catch (error) {
      console.error('Failed to fetch auto-predict settings:', error);
    }
  };

  const saveAutoPredict = async () => {
    setSavingAutoPredict(true);
    try {
      await axios.post(`${API_URL}/settings/auto-predict`, autoPredict);
      showMessage('Auto-predict settings saved', 'success');
    } catch (error) {
      showMessage('Failed to save auto-predict settings', 'error');
    }
    setSavingAutoPredict(false);
  };

  const fetchServerUrl = async () => {
    try {
      const response = await axios.get(`${API_URL}/server-url`);
      setServerUrl(response.data.url);
    } catch (error) {
      console.error('Failed to fetch server URL:', error);
    }
  };

  const showMessage = (msg: string, type: 'success' | 'error') => {
    setMessage(msg);
    setMessageType(type);
    setTimeout(() => setMessage(''), 5000);
  };

  const tabStyle = (tab: Tab): React.CSSProperties => ({
    padding: '10px 24px',
    border: 'none',
    background: activeTab === tab ? '#e94560' : 'transparent',
    color: activeTab === tab ? '#fff' : '#888',
    fontSize: '1em',
    fontWeight: activeTab === tab ? 'bold' : 'normal',
    cursor: 'pointer',
    borderRadius: '8px 8px 0 0',
    transition: 'background 0.2s, color 0.2s',
  });

  // Password gate
  if (!unlocked) {
    return (
      <div className="page">
        <Link to="/" className="back-link">&larr; Back to Home</Link>
        <h1>Settings</h1>
        <div className="collection-form">
          <h3>Enter Password</h3>
          <p style={{ color: '#888', marginBottom: '15px' }}>
            Settings are password-protected.
          </p>
          <input
            type="password"
            value={passwordInput}
            onChange={(e) => { setPasswordInput(e.target.value); setPasswordError(false); }}
            onKeyDown={handleKeyDown}
            placeholder="Password"
            style={{
              width: '100%',
              padding: '12px',
              borderRadius: '8px',
              border: passwordError ? '2px solid #e74c3c' : '2px solid #0f3460',
              background: '#0f3460',
              color: '#fff',
              fontSize: '1em',
              marginBottom: '10px',
              outline: 'none',
            }}
            autoFocus
          />
          {passwordError && (
            <p style={{ color: '#e74c3c', margin: '0 0 10px 0', fontSize: '0.9em' }}>
              Incorrect password
            </p>
          )}
          <button className="btn btn-primary" onClick={handleUnlock}>
            Unlock
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Settings</h1>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '4px', marginBottom: '20px', borderBottom: '2px solid #16213e' }}>
        <button style={tabStyle('general')} onClick={() => setActiveTab('general')}>General</button>
        <button style={tabStyle('dev')} onClick={() => setActiveTab('dev')}>Dev Features</button>
      </div>

      {message && (
        <div
          style={{
            background: messageType === 'success' ? '#27ae60' : '#c0392b',
            color: 'white',
            padding: '10px',
            borderRadius: '5px',
            marginBottom: '20px'
          }}
        >
          {message}
        </div>
      )}

      {activeTab === 'general' && (
        <>
          <div className="collection-form">
            <h3>Volume</h3>
            <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
              <span style={{ fontSize: '1.2em', minWidth: '30px' }}>&#128264;</span>
              <input
                type="range"
                min="0"
                max="100"
                value={volume}
                onChange={(e) => changeVolume(parseInt(e.target.value))}
                style={{ flex: 1, accentColor: '#e94560' }}
              />
              <span style={{ fontSize: '1.2em', minWidth: '30px' }}>&#128266;</span>
              <span style={{ minWidth: '45px', textAlign: 'right', fontWeight: 'bold' }}>{volume}%</span>
            </div>
          </div>

          <div className="collection-form">
            <h3>Auto-Predict on Boot</h3>
            <p style={{ color: '#888', marginBottom: '15px' }}>
              Automatically start detecting when the device powers on using all trained models.
              Each model will run its assigned behaviors when it detects a match.
            </p>

            <div className="form-group">
              <label>
                <input
                  type="checkbox"
                  checked={autoPredict.enabled}
                  onChange={(e) => setAutoPredict({ enabled: e.target.checked })}
                  style={{ marginRight: '10px' }}
                />
                Enable auto-predict on boot
              </label>
            </div>

            <button
              className="btn btn-primary"
              onClick={saveAutoPredict}
              disabled={savingAutoPredict}
            >
              {savingAutoPredict ? 'Saving...' : 'Save Auto-Predict Settings'}
            </button>
          </div>

          {serverUrl && (
            <div className="collection-form">
              <h3>Server URL</h3>
              <p style={{ color: '#888', marginBottom: '10px' }}>
                Access this device from your browser:
              </p>
              <div style={{ background: '#0f3460', padding: '15px', borderRadius: '5px' }}>
                <code style={{ color: '#e94560', fontSize: '1.1em' }}>{serverUrl}</code>
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'dev' && (
        <div className="collection-form">
          <h3>Claude AI Terminal</h3>
          <p style={{ color: '#888', marginBottom: '15px' }}>
            Open an interactive Claude Code terminal to modify this project directly.
          </p>
          <button
            className="btn btn-primary"
            onClick={() => navigate('/claude')}
          >
            Open Claude AI Terminal
          </button>
        </div>
      )}
    </div>
  );
};

export default SettingsPage;
