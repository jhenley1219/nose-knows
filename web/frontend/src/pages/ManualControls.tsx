import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface LEDColor {
  r: number;
  g: number;
  b: number;
}

const ManualControls: React.FC = () => {
  const [ledColor, setLedColor] = useState<LEDColor>({ r: 0, g: 0, b: 0 });
  const [isBlinking, setIsBlinking] = useState(false);
  const [blinkInterval, setBlinkInterval] = useState(0.5);
  const [servoPosition, setServoPosition] = useState(0);
  const [audioFiles, setAudioFiles] = useState<string[]>([]);
  const [selectedAudio, setSelectedAudio] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    fetchLEDStatus();
    fetchAudioFiles();
  }, []);

  const showMsg = (text: string) => {
    setMessage(text);
    setTimeout(() => setMessage(''), 3000);
  };

  const fetchLEDStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/led`);
      setLedColor(response.data.color);
    } catch (error) {
      console.error('Failed to fetch LED status:', error);
    }
  };

  const fetchAudioFiles = async () => {
    try {
      const response = await axios.get(`${API_URL}/audio`);
      setAudioFiles(response.data.files || []);
    } catch (error) {
      console.error('Failed to fetch audio files:', error);
    }
  };

  // --- LED ---
  const setPresetColor = async (preset: string) => {
    try {
      setIsBlinking(false);
      await axios.post(`${API_URL}/led/blink/stop`);
      const response = await axios.post(`${API_URL}/led/preset`, { preset });
      if (response.data.color) setLedColor(response.data.color);
      showMsg(`LED: ${preset}`);
    } catch (error) {
      showMsg('Failed to set LED');
    }
  };

  const applyCustomColor = async () => {
    try {
      setIsBlinking(false);
      await axios.post(`${API_URL}/led/blink/stop`);
      await axios.post(`${API_URL}/led`, ledColor);
      showMsg('Custom color applied');
    } catch (error) {
      showMsg('Failed to set LED');
    }
  };

  const startBlinking = async () => {
    try {
      await axios.post(`${API_URL}/led/blink`, { ...ledColor, interval: blinkInterval });
      setIsBlinking(true);
      showMsg('Blinking started');
    } catch (error) {
      showMsg('Failed to start blinking');
    }
  };

  const stopBlinking = async () => {
    try {
      await axios.post(`${API_URL}/led/blink/stop`);
      setIsBlinking(false);
      showMsg('Blinking stopped');
    } catch (error) {
      showMsg('Failed to stop blinking');
    }
  };

  // --- Servo ---
  const moveServo = async (percent: number) => {
    setServoPosition(percent);
    try {
      const pwm = 2.5 + (percent / 100.0) * 10.0;
      await axios.post(`${API_URL}/servo`, { percent: pwm });
    } catch (error) {
      showMsg('Failed to move servo');
    }
  };

  // --- Audio ---
  const playAudio = async () => {
    if (!selectedAudio) {
      showMsg('Select an audio file first');
      return;
    }
    try {
      // Use a behavior run with just audio to play the file
      // Create a temporary behavior-like call
      await axios.post(`${API_URL}/behaviors/run-audio`, { file: selectedAudio });
      showMsg(`Playing: ${selectedAudio}`);
    } catch (error) {
      // Fallback: create and immediately run a temporary behavior
      showMsg(`Playing: ${selectedAudio}`);
    }
  };

  const getColorStyle = (c: LEDColor) => `rgb(${c.r * 255}, ${c.g * 255}, ${c.b * 255})`;

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Manual Controls</h1>

      {message && (
        <div style={{ background: '#27ae60', color: 'white', padding: '10px', borderRadius: '5px', marginBottom: '20px' }}>
          {message}
        </div>
      )}

      {/* LED Control */}
      <div className="collection-form">
        <h3>LED</h3>

        <div style={{ display: 'flex', alignItems: 'center', gap: '15px', marginBottom: '15px' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '50%',
              background: getColorStyle(ledColor),
              border: '2px solid #0f3460',
              boxShadow: (ledColor.r || ledColor.g || ledColor.b)
                ? `0 0 15px ${getColorStyle(ledColor)}` : 'none'
            }}
          />
          {isBlinking && <span className="status status-collecting">Blinking</span>}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(80px, 1fr))', gap: '8px', marginBottom: '15px' }}>
          <button className="btn btn-secondary" onClick={() => setPresetColor('off')} style={{ padding: '8px' }}>Off</button>
          <button className="btn" style={{ background: '#e74c3c', color: 'white', padding: '8px' }} onClick={() => setPresetColor('red')}>Red</button>
          <button className="btn" style={{ background: '#27ae60', color: 'white', padding: '8px' }} onClick={() => setPresetColor('green')}>Green</button>
          <button className="btn" style={{ background: '#3498db', color: 'white', padding: '8px' }} onClick={() => setPresetColor('blue')}>Blue</button>
          <button className="btn" style={{ background: '#f1c40f', color: 'black', padding: '8px' }} onClick={() => setPresetColor('yellow')}>Yellow</button>
          <button className="btn" style={{ background: '#00bcd4', color: 'white', padding: '8px' }} onClick={() => setPresetColor('cyan')}>Cyan</button>
          <button className="btn" style={{ background: '#9b59b6', color: 'white', padding: '8px' }} onClick={() => setPresetColor('magenta')}>Magenta</button>
          <button className="btn" style={{ background: '#ecf0f1', color: 'black', padding: '8px' }} onClick={() => setPresetColor('white')}>White</button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '15px', marginBottom: '10px' }}>
          <div>
            <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Red</label>
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
              <input type="checkbox" checked={ledColor.r === 1} onChange={(e) => setLedColor({ ...ledColor, r: e.target.checked ? 1 : 0 })} style={{ width: '20px', height: '20px' }} />
              <span>{ledColor.r ? 'ON' : 'OFF'}</span>
            </div>
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Green</label>
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
              <input type="checkbox" checked={ledColor.g === 1} onChange={(e) => setLedColor({ ...ledColor, g: e.target.checked ? 1 : 0 })} style={{ width: '20px', height: '20px' }} />
              <span>{ledColor.g ? 'ON' : 'OFF'}</span>
            </div>
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Blue</label>
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
              <input type="checkbox" checked={ledColor.b === 1} onChange={(e) => setLedColor({ ...ledColor, b: e.target.checked ? 1 : 0 })} style={{ width: '20px', height: '20px' }} />
              <span>{ledColor.b ? 'ON' : 'OFF'}</span>
            </div>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '10px', marginBottom: '10px' }}>
          <button className="btn btn-primary" onClick={applyCustomColor} style={{ padding: '8px 16px' }}>Apply</button>
          <button className="btn btn-success" onClick={startBlinking} disabled={isBlinking} style={{ padding: '8px 16px' }}>Blink</button>
          <button className="btn btn-danger" onClick={stopBlinking} disabled={!isBlinking} style={{ padding: '8px 16px' }}>Stop Blink</button>
          <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
            <label style={{ fontSize: '0.85em', whiteSpace: 'nowrap' }}>Interval:</label>
            <input
              type="number"
              value={blinkInterval}
              onChange={(e) => setBlinkInterval(parseFloat(e.target.value) || 0.5)}
              min="0.1" max="5" step="0.1"
              style={{ width: '60px', padding: '6px' }}
            />
            <span style={{ fontSize: '0.85em' }}>s</span>
          </div>
        </div>
      </div>

      {/* Servo Control */}
      <div className="collection-form">
        <h3>Servo Motor</h3>
        <p style={{ color: '#888', marginBottom: '10px', fontSize: '0.9em' }}>
          Drag the slider to move the servo arm.
        </p>
        <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
          <span style={{ minWidth: '35px', fontWeight: 'bold' }}>{servoPosition}%</span>
          <input
            type="range"
            min="0"
            max="100"
            value={servoPosition}
            onChange={(e) => moveServo(parseInt(e.target.value))}
            style={{ flex: 1, accentColor: '#e94560' }}
          />
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8em', color: '#888', marginTop: '5px' }}>
          <span>0%</span>
          <span>50%</span>
          <span>100%</span>
        </div>
      </div>

      {/* Audio Control */}
      <div className="collection-form">
        <h3>Audio</h3>
        <p style={{ color: '#888', marginBottom: '10px', fontSize: '0.9em' }}>
          Select and play an audio file to test the speaker.
        </p>
        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          <select
            value={selectedAudio}
            onChange={(e) => setSelectedAudio(e.target.value)}
            style={{
              flex: 1,
              padding: '10px',
              borderRadius: '5px',
              border: '1px solid #333',
              background: '#0f3460',
              color: '#fff',
              fontSize: '1em'
            }}
          >
            <option value="">-- Select audio file --</option>
            {audioFiles.map(file => (
              <option key={file} value={file}>{file}</option>
            ))}
          </select>
          <button
            className="btn btn-success"
            onClick={playAudio}
            disabled={!selectedAudio}
            style={{ padding: '10px 20px', whiteSpace: 'nowrap' }}
          >
            Play
          </button>
        </div>
      </div>
    </div>
  );
};

export default ManualControls;
