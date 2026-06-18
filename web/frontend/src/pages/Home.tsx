import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface SystemStatus {
  sensor_ready: boolean;
  gpio_ready: boolean;
  collecting: boolean;
  prediction_active: boolean;
  simulation_mode: boolean;
  has_sensor_library?: boolean;
  has_gpio_library?: boolean;
  sensor_hardware_connected?: boolean;
  gpio_hardware_connected?: boolean;
}

interface InitResponse {
  success: boolean;
  gpio_ready: boolean;
  sensor_ready: boolean;
  simulation_mode: boolean;
  errors: string[];
  warnings: string[];
}

interface PredictionStatus {
  active: boolean;
  prediction: {
    label: string | null;
    confidence: number;
    model?: string;
    timestamp: number;
  };
}

interface ModelInfo {
  name: string;
  labels: string[];
  label_behaviors?: Record<string, string>;
}

const Home: React.FC = () => {
  const navigate = useNavigate();
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [initializing, setInitializing] = useState(false);
  const [initMessage, setInitMessage] = useState<{ type: 'success' | 'error' | 'warning'; text: string } | null>(null);
  const [prediction, setPrediction] = useState<PredictionStatus | null>(null);
  const [behaviorMap, setBehaviorMap] = useState<Record<string, string>>({});
  const [labelBehaviorMap, setLabelBehaviorMap] = useState<Record<string, Record<string, string>>>({});
  const [stopping, setStopping] = useState(false);
  const [starting, setStarting] = useState(false);
  const [pendingNav, setPendingNav] = useState<string | null>(null);
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    fetchStatus();
    fetchBehaviors();
    fetchModels();

    pollRef.current = setInterval(fetchPrediction, 2000);
    fetchPrediction();

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const fetchStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/status`);
      setStatus(response.data);
    } catch (error) {
      console.error('Failed to fetch status:', error);
    }
  };

  const fetchPrediction = async () => {
    try {
      const response = await axios.get(`${API_URL}/predict/status`);
      setPrediction(response.data);
    } catch (error) {
      console.error('Failed to fetch prediction:', error);
    }
  };

  const fetchBehaviors = async () => {
    try {
      const response = await axios.get(`${API_URL}/behaviors`);
      const map: Record<string, string> = {};
      for (const b of response.data.behaviors) {
        map[b.id] = b.name;
      }
      setBehaviorMap(map);
    } catch (error) {
      console.error('Failed to fetch behaviors:', error);
    }
  };

  const fetchModels = async () => {
    try {
      const response = await axios.get(`${API_URL}/models`);
      const map: Record<string, Record<string, string>> = {};
      for (const m of response.data.models as ModelInfo[]) {
        if (m.label_behaviors) {
          map[m.name] = m.label_behaviors;
        }
      }
      setLabelBehaviorMap(map);
    } catch (error) {
      console.error('Failed to fetch models:', error);
    }
  };

  const getBehaviorName = (): string | null => {
    if (!prediction?.prediction?.label || !prediction?.prediction?.model) return null;
    const modelName = prediction.prediction.model;
    const label = prediction.prediction.label;
    const modelBehaviors = labelBehaviorMap[modelName];
    if (modelBehaviors && modelBehaviors[label]) {
      const behaviorId = modelBehaviors[label];
      return behaviorMap[behaviorId] || null;
    }
    return null;
  };

  const stopPrediction = async () => {
    setStopping(true);
    try {
      await axios.post(`${API_URL}/predict/stop`);
      await fetchPrediction();
    } catch (error) {
      console.error('Failed to stop prediction:', error);
    }
    setStopping(false);
  };

  const startPrediction = async () => {
    setStarting(true);
    try {
      await axios.post(`${API_URL}/predict/restart`);
      await fetchPrediction();
    } catch (error) {
      console.error('Failed to start prediction:', error);
    }
    setStarting(false);
  };

  const handleNav = (path: string) => {
    if (prediction?.active) {
      setPendingNav(path);
    } else {
      navigate(path);
    }
  };

  const handleModalStop = async () => {
    setStopping(true);
    try {
      await axios.post(`${API_URL}/predict/stop`);
      await fetchPrediction();
    } catch (error) {
      console.error('Failed to stop prediction:', error);
    }
    setStopping(false);
    const dest = pendingNav;
    setPendingNav(null);
    if (dest) navigate(dest);
  };

  const initializeSystem = async () => {
    setInitializing(true);
    setInitMessage(null);
    try {
      const response = await axios.post<InitResponse>(`${API_URL}/init`);
      const data = response.data;

      await fetchStatus();

      if (data.errors && data.errors.length > 0) {
        setInitMessage({ type: 'error', text: data.errors.join('. ') });
      } else if (data.warnings && data.warnings.length > 0) {
        setInitMessage({ type: 'warning', text: data.warnings.join('. ') });
      } else if (data.success) {
        setInitMessage({ type: 'success', text: 'System initialized successfully!' });
        setTimeout(() => setInitMessage(null), 3000);
      }
    } catch (error) {
      console.error('Failed to initialize:', error);
      setInitMessage({ type: 'error', text: 'Failed to connect to server' });
    }
    setInitializing(false);
  };

  const isPredicting = prediction?.active ?? false;

  return (
    <div className="page">
      <h1>Welcome to BME688 Sniffer</h1>

      {initMessage && (
        <div style={{
          padding: '10px 15px',
          borderRadius: '5px',
          marginBottom: '15px',
          background: initMessage.type === 'error' ? '#e74c3c' :
                     initMessage.type === 'warning' ? '#f39c12' : '#27ae60',
          color: initMessage.type === 'warning' ? 'black' : 'white'
        }}>
          {initMessage.text}
        </div>
      )}

      {status && (
        <div style={{ marginBottom: '20px' }}>
          <div style={{ marginBottom: '10px' }}>
            <p style={{ margin: '5px 0' }}>
              <strong>Sensor:</strong>{' '}
              {status.sensor_ready ? (
                <span className="status status-predicting">Ready</span>
              ) : (
                <span className="status status-idle">Not Initialized</span>
              )}
              {status.simulation_mode && (
                <span className="status status-training" style={{ marginLeft: '10px' }}>
                  Simulation Mode
                </span>
              )}
            </p>
            <p style={{ margin: '5px 0' }}>
              <strong>GPIO/LED:</strong>{' '}
              {status.gpio_ready ? (
                <span className="status status-predicting">Ready</span>
              ) : (
                <span className="status status-idle">Not Available</span>
              )}
            </p>
          </div>

          {(!status.sensor_ready || !status.gpio_ready) && (
            <button
              className="btn btn-primary"
              onClick={initializeSystem}
              disabled={initializing}
            >
              {initializing ? 'Initializing...' : 'Initialize System'}
            </button>
          )}

          {status.sensor_ready && status.gpio_ready && (
            <p style={{ color: '#27ae60', fontWeight: 'bold' }}>
              All systems operational
            </p>
          )}
        </div>
      )}

      {/* Live Detection Status */}
      {isPredicting && !prediction!.prediction.label && (
        <div style={{
          background: '#16213e',
          borderRadius: '10px',
          padding: '15px 20px',
          marginBottom: '20px',
          border: '1px solid #0f3460',
          display: 'flex',
          alignItems: 'center',
          gap: '12px',
        }}>
          <span style={{
            display: 'inline-block',
            width: '18px',
            height: '18px',
            border: '3px solid #0f3460',
            borderTopColor: '#27ae60',
            borderRadius: '50%',
            animation: 'spin 0.8s linear infinite',
          }} />
          <span style={{ color: '#888', fontSize: '0.9em' }}>Starting detection...</span>
        </div>
      )}

      {isPredicting && prediction!.prediction.label && (
        <div style={{
          background: '#16213e',
          borderRadius: '10px',
          padding: '15px 20px',
          marginBottom: '20px',
          border: '1px solid #0f3460',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span style={{
                display: 'inline-block',
                width: '10px',
                height: '10px',
                borderRadius: '50%',
                background: '#27ae60',
                animation: 'pulse 1.5s ease-in-out infinite',
              }} />
              <strong style={{ color: '#888', fontSize: '0.85em', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                Live Detection
              </strong>
            </div>
            <button
              onClick={stopPrediction}
              disabled={stopping}
              style={{
                background: '#e74c3c',
                color: '#fff',
                border: 'none',
                borderRadius: '6px',
                padding: '6px 16px',
                fontSize: '0.85em',
                fontWeight: 'bold',
                cursor: stopping ? 'not-allowed' : 'pointer',
                opacity: stopping ? 0.6 : 1,
              }}
            >
              {stopping ? 'Stopping...' : 'Stop'}
            </button>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '12px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '1.5em', fontWeight: 'bold', color: '#e94560' }}>
              {prediction!.prediction.label}
            </span>
            <span style={{ color: '#888', fontSize: '0.9em' }}>
              {Math.round(prediction!.prediction.confidence * 100)}% confidence
            </span>
            {prediction!.prediction.model && (
              <span style={{ color: '#555', fontSize: '0.85em' }}>
                via {prediction!.prediction.model}
              </span>
            )}
          </div>
          {getBehaviorName() && (
            <div style={{ marginTop: '6px', color: '#f39c12', fontSize: '0.9em' }}>
              Behavior: {getBehaviorName()}
            </div>
          )}
        </div>
      )}

      {prediction && !isPredicting && (
        <div style={{
          background: '#16213e',
          borderRadius: '10px',
          padding: '15px 20px',
          marginBottom: '20px',
          border: '1px solid #0f3460',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}>
          <span style={{ color: '#555', fontSize: '0.9em' }}>
            Detection stopped
          </span>
          <button
            onClick={startPrediction}
            disabled={starting}
            style={{
              background: '#27ae60',
              color: '#fff',
              border: 'none',
              borderRadius: '6px',
              padding: '6px 16px',
              fontSize: '0.85em',
              fontWeight: 'bold',
              cursor: starting ? 'not-allowed' : 'pointer',
              opacity: starting ? 0.6 : 1,
            }}
          >
            {starting ? 'Starting...' : 'Start Detection'}
          </button>
        </div>
      )}

      <div className="nav-cards">
        <div className="nav-card" onClick={() => handleNav('/train')}>
          <div className="icon">&#128218;</div>
          <h2>Train</h2>
          <p>Collect samples and train a new model to detect different gases or odors</p>
        </div>

        <div className="nav-card" onClick={() => handleNav('/models')}>
          <div className="icon">&#128202;</div>
          <h2>Models</h2>
          <p>View and manage your trained models</p>
        </div>

        <div className="nav-card" onClick={() => handleNav('/behaviors')}>
          <div className="icon">&#127917;</div>
          <h2>Behaviors</h2>
          <p>Create and run coordinated sound, LED, and servo actions</p>
        </div>

        <div className="nav-card" onClick={() => handleNav('/controls')}>
          <div className="icon">&#128295;</div>
          <h2>Manual Controls</h2>
          <p>Test LED, servo motor, and audio speaker directly</p>
        </div>

        <div className="nav-card" onClick={() => handleNav('/settings')}>
          <div className="icon">&#9881;</div>
          <h2>Settings</h2>
          <p>Volume, auto-predict on boot, and server info</p>
        </div>
      </div>

      {/* Stop-prediction modal */}
      {pendingNav && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(0,0,0,0.7)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1000,
        }}>
          <div style={{
            background: '#16213e',
            borderRadius: '12px',
            padding: '24px',
            maxWidth: '380px',
            width: '90%',
            border: '1px solid #0f3460',
          }}>
            <h3 style={{ margin: '0 0 12px 0', color: '#fff' }}>Detection Running</h3>
            <p style={{ color: '#aaa', margin: '0 0 20px 0', lineHeight: 1.5 }}>
              The nose is currently detecting. Stop detection to continue?
            </p>
            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                onClick={handleModalStop}
                disabled={stopping}
                style={{
                  flex: 1,
                  background: '#e74c3c',
                  color: '#fff',
                  border: 'none',
                  borderRadius: '8px',
                  padding: '12px',
                  fontSize: '1em',
                  fontWeight: 'bold',
                  cursor: stopping ? 'not-allowed' : 'pointer',
                  opacity: stopping ? 0.6 : 1,
                }}
              >
                {stopping ? 'Stopping...' : 'Stop & Continue'}
              </button>
              <button
                onClick={() => setPendingNav(null)}
                disabled={stopping}
                style={{
                  flex: 1,
                  background: '#0f3460',
                  color: '#fff',
                  border: 'none',
                  borderRadius: '8px',
                  padding: '12px',
                  fontSize: '1em',
                  cursor: 'pointer',
                }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Home;
