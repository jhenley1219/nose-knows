import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface AlertMode {
  id: string;
  name: string;
  description: string;
  icon: string;
  color: string;
}

const alertModes: AlertMode[] = [
  {
    id: 'allergens',
    name: 'Allergens',
    description: 'Plays sneeze sound to indicate allergen detection',
    icon: '🤧',
    color: '#f39c12'
  },
  {
    id: 'toxins',
    name: 'Toxins',
    description: 'Blinks red LED and plays sneeze sound for toxic substance alert',
    icon: '☠️',
    color: '#e74c3c'
  },
  {
    id: 'particulates',
    name: 'Particulates',
    description: 'Plays nose-blowing sound for particulate matter detection',
    icon: '💨',
    color: '#95a5a6'
  },
  {
    id: 'bad_smell',
    name: 'Bad Smell',
    description: 'Moves servo to indicate bad odor detection',
    icon: '👃',
    color: '#9b59b6'
  },
  {
    id: 'low_oxygen',
    name: 'Low Oxygen',
    description: 'Flashes red LED and plays snore sound for low oxygen warning',
    icon: '😴',
    color: '#3498db'
  }
];

const Responses: React.FC = () => {
  const [activeAlert, setActiveAlert] = useState<string | null>(null);
  const [message, setMessage] = useState('');
  const [isError, setIsError] = useState(false);

  const triggerAlert = async (alertId: string) => {
    try {
      setActiveAlert(alertId);
      const response = await axios.post(`${API_URL}/responses/trigger`, {
        alert_type: alertId
      });

      if (response.data.success) {
        setIsError(false);
        setMessage(`${alertModes.find(a => a.id === alertId)?.name} alert triggered`);
      } else {
        setIsError(true);
        setMessage(response.data.error || 'Failed to trigger alert');
      }

      setTimeout(() => {
        setMessage('');
        setActiveAlert(null);
      }, 3000);
    } catch (error) {
      console.error('Failed to trigger alert:', error);
      setIsError(true);
      setMessage('Failed to trigger alert');
      setActiveAlert(null);
      setTimeout(() => setMessage(''), 3000);
    }
  };

  const stopAllAlerts = async () => {
    try {
      await axios.post(`${API_URL}/responses/stop`);
      setActiveAlert(null);
      setIsError(false);
      setMessage('All alerts stopped');
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      console.error('Failed to stop alerts:', error);
      setIsError(true);
      setMessage('Failed to stop alerts');
      setTimeout(() => setMessage(''), 3000);
    }
  };

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Alert Responses</h1>
      <p style={{ color: '#888', marginBottom: '20px' }}>
        Trigger different alert modes to test audio, LED, and servo responses
      </p>

      {message && (
        <div style={{
          background: isError ? '#e74c3c' : '#27ae60',
          color: 'white',
          padding: '10px',
          borderRadius: '5px',
          marginBottom: '20px'
        }}>
          {message}
        </div>
      )}

      <div className="collection-form">
        <h3>Alert Modes</h3>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
          gap: '15px',
          marginBottom: '20px'
        }}>
          {alertModes.map((alert) => (
            <button
              key={alert.id}
              className="btn"
              onClick={() => triggerAlert(alert.id)}
              disabled={activeAlert !== null}
              style={{
                background: activeAlert === alert.id ? alert.color : '#1a1a2e',
                color: 'white',
                border: `2px solid ${alert.color}`,
                padding: '15px',
                textAlign: 'left',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px',
                opacity: activeAlert !== null && activeAlert !== alert.id ? 0.5 : 1,
                cursor: activeAlert !== null ? 'not-allowed' : 'pointer'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <span style={{ fontSize: '1.5em' }}>{alert.icon}</span>
                <span style={{ fontWeight: 'bold', fontSize: '1.1em' }}>{alert.name}</span>
              </div>
              <span style={{ fontSize: '0.85em', color: '#ccc' }}>
                {alert.description}
              </span>
            </button>
          ))}
        </div>

        <button
          className="btn btn-danger"
          onClick={stopAllAlerts}
          style={{ width: '100%' }}
        >
          Stop All Alerts
        </button>
      </div>

      <div className="collection-form" style={{ marginTop: '20px' }}>
        <h3>Alert Actions Reference</h3>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '2px solid #0f3460' }}>
              <th style={{ textAlign: 'left', padding: '10px' }}>Alert</th>
              <th style={{ textAlign: 'left', padding: '10px' }}>LED</th>
              <th style={{ textAlign: 'left', padding: '10px' }}>Audio</th>
              <th style={{ textAlign: 'left', padding: '10px' }}>Servo</th>
            </tr>
          </thead>
          <tbody>
            <tr style={{ borderBottom: '1px solid #0f3460' }}>
              <td style={{ padding: '10px' }}>Allergens</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
              <td style={{ padding: '10px' }}>sneeze.mp3</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
            </tr>
            <tr style={{ borderBottom: '1px solid #0f3460' }}>
              <td style={{ padding: '10px' }}>Toxins</td>
              <td style={{ padding: '10px', color: '#e74c3c' }}>Blink Red</td>
              <td style={{ padding: '10px' }}>sneeze.mp3</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
            </tr>
            <tr style={{ borderBottom: '1px solid #0f3460' }}>
              <td style={{ padding: '10px' }}>Particulates</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
              <td style={{ padding: '10px' }}>blowing-nose.mp3</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
            </tr>
            <tr style={{ borderBottom: '1px solid #0f3460' }}>
              <td style={{ padding: '10px' }}>Bad Smell</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
              <td style={{ padding: '10px' }}>Move</td>
            </tr>
            <tr>
              <td style={{ padding: '10px' }}>Low Oxygen</td>
              <td style={{ padding: '10px', color: '#e74c3c' }}>Flash Red</td>
              <td style={{ padding: '10px' }}>snore.mp3</td>
              <td style={{ padding: '10px', color: '#888' }}>-</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default Responses;
