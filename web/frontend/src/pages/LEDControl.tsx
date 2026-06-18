import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface LEDColor {
  r: number;
  g: number;
  b: number;
}

interface LEDStatus {
  color: LEDColor;
  gpio_ready: boolean;
}

const LEDControl: React.FC = () => {
  const [ledStatus, setLedStatus] = useState<LEDStatus | null>(null);
  const [customColor, setCustomColor] = useState<LEDColor>({ r: 0, g: 0, b: 0 });
  const [isBlinking, setIsBlinking] = useState(false);
  const [blinkInterval, setBlinkInterval] = useState(0.5);
  const [message, setMessage] = useState('');

  useEffect(() => {
    fetchLEDStatus();
  }, []);

  const fetchLEDStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/led`);
      setLedStatus(response.data);
      setCustomColor(response.data.color);
    } catch (error) {
      console.error('Failed to fetch LED status:', error);
    }
  };

  const setPresetColor = async (preset: string) => {
    try {
      setIsBlinking(false);
      await axios.post(`${API_URL}/led/blink/stop`);
      const response = await axios.post(`${API_URL}/led/preset`, { preset });
      if (response.data.color) {
        setCustomColor(response.data.color);
        setLedStatus(prev => prev ? { ...prev, color: response.data.color } : null);
      }
      setMessage(`Set to ${preset}`);
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      console.error('Failed to set preset:', error);
      setMessage('Failed to set color');
    }
  };

  const setCustomLEDColor = async () => {
    try {
      setIsBlinking(false);
      await axios.post(`${API_URL}/led/blink/stop`);
      await axios.post(`${API_URL}/led`, customColor);
      setLedStatus(prev => prev ? { ...prev, color: customColor } : null);
      setMessage('Custom color set');
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      console.error('Failed to set color:', error);
      setMessage('Failed to set color');
    }
  };

  const startBlinking = async () => {
    try {
      await axios.post(`${API_URL}/led/blink`, {
        ...customColor,
        interval: blinkInterval
      });
      setIsBlinking(true);
      setMessage('LED blinking started');
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      console.error('Failed to start blinking:', error);
      setMessage('Failed to start blinking');
    }
  };

  const stopBlinking = async () => {
    try {
      await axios.post(`${API_URL}/led/blink/stop`);
      setIsBlinking(false);
      setCustomColor({ r: 0, g: 0, b: 0 });
      setLedStatus(prev => prev ? { ...prev, color: { r: 0, g: 0, b: 0 } } : null);
      setMessage('LED blinking stopped');
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      console.error('Failed to stop blinking:', error);
      setMessage('Failed to stop blinking');
    }
  };

  const getColorName = (color: LEDColor): string => {
    const { r, g, b } = color;
    if (r === 0 && g === 0 && b === 0) return 'Off';
    if (r === 1 && g === 0 && b === 0) return 'Red';
    if (r === 0 && g === 1 && b === 0) return 'Green';
    if (r === 0 && g === 0 && b === 1) return 'Blue';
    if (r === 1 && g === 1 && b === 0) return 'Yellow';
    if (r === 0 && g === 1 && b === 1) return 'Cyan';
    if (r === 1 && g === 0 && b === 1) return 'Magenta';
    if (r === 1 && g === 1 && b === 1) return 'White';
    return 'Custom';
  };

  const getColorStyle = (color: LEDColor): string => {
    const { r, g, b } = color;
    return `rgb(${r * 255}, ${g * 255}, ${b * 255})`;
  };

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>LED Control</h1>

      {ledStatus && !ledStatus.gpio_ready && (
        <div style={{ background: '#f39c12', color: 'black', padding: '10px', borderRadius: '5px', marginBottom: '20px' }}>
          GPIO not initialized. LED controls are in simulation mode.
        </div>
      )}

      {message && (
        <div style={{ background: '#27ae60', color: 'white', padding: '10px', borderRadius: '5px', marginBottom: '20px' }}>
          {message}
        </div>
      )}

      <div className="collection-form">
        <h3>Current Status</h3>
        {ledStatus && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
            <div
              style={{
                width: '60px',
                height: '60px',
                borderRadius: '50%',
                background: getColorStyle(ledStatus.color),
                border: '3px solid #0f3460',
                boxShadow: ledStatus.color.r || ledStatus.color.g || ledStatus.color.b
                  ? `0 0 20px ${getColorStyle(ledStatus.color)}`
                  : 'none'
              }}
            />
            <div>
              <p style={{ margin: 0, fontSize: '1.2em', fontWeight: 'bold' }}>
                {getColorName(ledStatus.color)}
              </p>
              <p style={{ margin: '5px 0 0', color: '#888' }}>
                R: {ledStatus.color.r}, G: {ledStatus.color.g}, B: {ledStatus.color.b}
              </p>
              {isBlinking && (
                <span className="status status-collecting">Blinking</span>
              )}
            </div>
          </div>
        )}
      </div>

      <div className="collection-form">
        <h3>Preset Colors</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(100px, 1fr))', gap: '10px' }}>
          <button className="btn btn-secondary" onClick={() => setPresetColor('off')}>
            Off
          </button>
          <button
            className="btn"
            style={{ background: '#e74c3c', color: 'white' }}
            onClick={() => setPresetColor('red')}
          >
            Red
          </button>
          <button
            className="btn"
            style={{ background: '#27ae60', color: 'white' }}
            onClick={() => setPresetColor('green')}
          >
            Green
          </button>
          <button
            className="btn"
            style={{ background: '#3498db', color: 'white' }}
            onClick={() => setPresetColor('blue')}
          >
            Blue
          </button>
          <button
            className="btn"
            style={{ background: '#f1c40f', color: 'black' }}
            onClick={() => setPresetColor('yellow')}
          >
            Yellow
          </button>
          <button
            className="btn"
            style={{ background: '#00bcd4', color: 'white' }}
            onClick={() => setPresetColor('cyan')}
          >
            Cyan
          </button>
          <button
            className="btn"
            style={{ background: '#9b59b6', color: 'white' }}
            onClick={() => setPresetColor('magenta')}
          >
            Magenta
          </button>
          <button
            className="btn"
            style={{ background: '#ecf0f1', color: 'black' }}
            onClick={() => setPresetColor('white')}
          >
            White
          </button>
        </div>
      </div>

      <div className="collection-form">
        <h3>Custom RGB Control</h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '15px', marginBottom: '15px' }}>
          <div>
            <label style={{ display: 'block', marginBottom: '5px' }}>Red</label>
            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <input
                type="checkbox"
                checked={customColor.r === 1}
                onChange={(e) => setCustomColor({ ...customColor, r: e.target.checked ? 1 : 0 })}
                style={{ width: '20px', height: '20px' }}
              />
              <span>{customColor.r ? 'ON' : 'OFF'}</span>
            </div>
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: '5px' }}>Green</label>
            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <input
                type="checkbox"
                checked={customColor.g === 1}
                onChange={(e) => setCustomColor({ ...customColor, g: e.target.checked ? 1 : 0 })}
                style={{ width: '20px', height: '20px' }}
              />
              <span>{customColor.g ? 'ON' : 'OFF'}</span>
            </div>
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: '5px' }}>Blue</label>
            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <input
                type="checkbox"
                checked={customColor.b === 1}
                onChange={(e) => setCustomColor({ ...customColor, b: e.target.checked ? 1 : 0 })}
                style={{ width: '20px', height: '20px' }}
              />
              <span>{customColor.b ? 'ON' : 'OFF'}</span>
            </div>
          </div>
        </div>
        <button className="btn btn-primary" onClick={setCustomLEDColor}>
          Apply Custom Color
        </button>
      </div>

      <div className="collection-form">
        <h3>Blink Mode</h3>
        <div className="form-group">
          <label>Blink Interval (seconds)</label>
          <input
            type="number"
            value={blinkInterval}
            onChange={(e) => setBlinkInterval(parseFloat(e.target.value) || 0.5)}
            min="0.1"
            max="5"
            step="0.1"
            style={{ width: '100px' }}
          />
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button
            className="btn btn-success"
            onClick={startBlinking}
            disabled={isBlinking}
          >
            Start Blinking
          </button>
          <button
            className="btn btn-danger"
            onClick={stopBlinking}
            disabled={!isBlinking}
          >
            Stop Blinking
          </button>
        </div>
      </div>
    </div>
  );
};

export default LEDControl;
