import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface LEDColor {
  r: number;
  g: number;
  b: number;
}

interface Behavior {
  id: string;
  name: string;
  audio: string;
  led: LEDColor;
  servo: number;
  created: string;
}

const Behaviors: React.FC = () => {
  const [behaviors, setBehaviors] = useState<Behavior[]>([]);
  const [audioFiles, setAudioFiles] = useState<string[]>([]);
  const [activeBehavior, setActiveBehavior] = useState<string | null>(null);
  const [message, setMessage] = useState('');
  const [showCreate, setShowCreate] = useState(false);

  // Form state for creating new behavior
  const [newName, setNewName] = useState('');
  const [newAudio, setNewAudio] = useState('');
  const [newLed, setNewLed] = useState<LEDColor>({ r: 0, g: 0, b: 0 });
  const [newServo, setNewServo] = useState(0);

  useEffect(() => {
    fetchBehaviors();
    fetchAudioFiles();
  }, []);

  const fetchBehaviors = async () => {
    try {
      const response = await axios.get(`${API_URL}/behaviors`);
      setBehaviors(response.data.behaviors || []);
      setActiveBehavior(response.data.active_behavior || null);
    } catch (error) {
      console.error('Failed to fetch behaviors:', error);
      setMessage('Failed to load behaviors. Is the server running?');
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

  const createBehavior = async () => {
    if (!newName.trim()) {
      setMessage('Please enter a behavior name');
      return;
    }

    try {
      await axios.post(`${API_URL}/behaviors`, {
        name: newName,
        audio: newAudio,
        led: newLed,
        servo: newServo
      });

      setMessage(`Behavior "${newName}" created`);
      setTimeout(() => setMessage(''), 3000);

      // Reset form
      setNewName('');
      setNewAudio('');
      setNewLed({ r: 0, g: 0, b: 0 });
      setNewServo(0);
      setShowCreate(false);

      fetchBehaviors();
    } catch (error: any) {
      console.error('Failed to create behavior:', error);
      setMessage(error.response?.data?.error || 'Failed to create behavior');
    }
  };

  const runBehavior = async (behaviorId: string) => {
    try {
      await axios.post(`${API_URL}/behaviors/run`, { id: behaviorId });
      setActiveBehavior(behaviorId);

      const behavior = behaviors.find(b => b.id === behaviorId);
      setMessage(`Running behavior: ${behavior?.name || behaviorId}`);
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      console.error('Failed to run behavior:', error);
      setMessage('Failed to run behavior');
    }
  };

  const deleteBehavior = async (behaviorId: string) => {
    if (behaviorId === 'base') {
      setMessage('Cannot delete the base behavior');
      return;
    }

    try {
      await axios.delete(`${API_URL}/behaviors/${behaviorId}`);
      setMessage('Behavior deleted');
      setTimeout(() => setMessage(''), 3000);
      fetchBehaviors();
    } catch (error) {
      console.error('Failed to delete behavior:', error);
      setMessage('Failed to delete behavior');
    }
  };

  const getColorStyle = (color: LEDColor): string => {
    return `rgb(${color.r * 255}, ${color.g * 255}, ${color.b * 255})`;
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

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Behaviors</h1>

      {message && (
        <div style={{
          padding: '10px 20px',
          background: message.includes('Failed') || message.includes('Cannot') ? '#e74c3c' : '#27ae60',
          borderRadius: '5px',
          marginBottom: '20px',
          color: 'white'
        }}>
          {message}
        </div>
      )}

      <div className="collection-form">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '15px' }}>
          <h3 style={{ margin: 0 }}>Saved Behaviors</h3>
          <button className="btn btn-primary" onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? 'Cancel' : '+ New Behavior'}
          </button>
        </div>

        {showCreate && (
          <div style={{
            background: '#0a1628',
            padding: '20px',
            borderRadius: '8px',
            marginBottom: '20px',
            border: '1px solid #1a3a5c'
          }}>
            <h4 style={{ marginTop: 0 }}>Create New Behavior</h4>

            <div className="form-group">
              <label>Behavior Name</label>
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Enter behavior name"
                style={{ width: '100%' }}
              />
            </div>

            <div className="form-group">
              <label>Sound</label>
              <select
                value={newAudio}
                onChange={(e) => setNewAudio(e.target.value)}
                style={{ width: '100%', padding: '8px', borderRadius: '4px' }}
              >
                <option value="">No Sound</option>
                {audioFiles.map(file => (
                  <option key={file} value={file}>{file}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label>LED Color</label>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '15px', marginTop: '10px' }}>
                <div>
                  <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Red</label>
                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={newLed.r === 1}
                      onChange={(e) => setNewLed({ ...newLed, r: e.target.checked ? 1 : 0 })}
                      style={{ width: '20px', height: '20px' }}
                    />
                    <span>{newLed.r ? 'ON' : 'OFF'}</span>
                  </div>
                </div>
                <div>
                  <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Green</label>
                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={newLed.g === 1}
                      onChange={(e) => setNewLed({ ...newLed, g: e.target.checked ? 1 : 0 })}
                      style={{ width: '20px', height: '20px' }}
                    />
                    <span>{newLed.g ? 'ON' : 'OFF'}</span>
                  </div>
                </div>
                <div>
                  <label style={{ display: 'block', marginBottom: '5px', fontSize: '0.9em' }}>Blue</label>
                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={newLed.b === 1}
                      onChange={(e) => setNewLed({ ...newLed, b: e.target.checked ? 1 : 0 })}
                      style={{ width: '20px', height: '20px' }}
                    />
                    <span>{newLed.b ? 'ON' : 'OFF'}</span>
                  </div>
                </div>
              </div>
              <div style={{ marginTop: '10px', display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div
                  style={{
                    width: '30px',
                    height: '30px',
                    borderRadius: '50%',
                    background: getColorStyle(newLed),
                    border: '2px solid #0f3460'
                  }}
                />
                <span>{getColorName(newLed)}</span>
              </div>
            </div>

            <div className="form-group">
              <label>Servo Position: {newServo}%</label>
              <input
                type="range"
                min="0"
                max="100"
                value={newServo}
                onChange={(e) => setNewServo(parseInt(e.target.value))}
                style={{ width: '100%' }}
              />
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8em', color: '#888' }}>
                <span>0%</span>
                <span>50%</span>
                <span>100%</span>
              </div>
            </div>

            <button className="btn btn-success" onClick={createBehavior}>
              Save Behavior
            </button>
          </div>
        )}

        <div className="model-list">
          {behaviors.map(behavior => (
            <div
              key={behavior.id}
              className="model-card"
              style={{
                border: activeBehavior === behavior.id ? '2px solid #27ae60' : '1px solid #1a3a5c',
                background: activeBehavior === behavior.id ? 'rgba(39, 174, 96, 0.1)' : undefined
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <h4 style={{ margin: '0 0 10px 0' }}>
                    {behavior.name}
                    {activeBehavior === behavior.id && (
                      <span className="status status-predicting" style={{ marginLeft: '10px' }}>Active</span>
                    )}
                  </h4>
                  <div style={{ fontSize: '0.9em', color: '#888' }}>
                    <p style={{ margin: '5px 0', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <strong>Sound:</strong> {behavior.audio || 'None'}
                    </p>
                    <p style={{ margin: '5px 0', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <strong>LED:</strong>
                      <span
                        style={{
                          display: 'inline-block',
                          width: '16px',
                          height: '16px',
                          borderRadius: '50%',
                          background: getColorStyle(behavior.led),
                          border: '1px solid #0f3460'
                        }}
                      />
                      {getColorName(behavior.led)}
                    </p>
                    <p style={{ margin: '5px 0' }}>
                      <strong>Servo:</strong> {behavior.servo}%
                    </p>
                  </div>
                </div>
                <div className="model-actions" style={{ display: 'flex', gap: '8px' }}>
                  <button
                    className="btn btn-success"
                    onClick={() => runBehavior(behavior.id)}
                    disabled={activeBehavior === behavior.id}
                    style={{ padding: '8px 12px' }}
                  >
                    {activeBehavior === behavior.id ? 'Active' : 'Run'}
                  </button>
                  {behavior.id !== 'base' && (
                    <button
                      className="btn btn-danger"
                      onClick={() => deleteBehavior(behavior.id)}
                      style={{ padding: '8px 12px' }}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}

          {behaviors.length === 0 && (
            <div className="empty-state">
              <p>No behaviors saved yet.</p>
              <p>Click "New Behavior" to create one.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Behaviors;
