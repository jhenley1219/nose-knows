import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface Sample {
  label: string;
  file_path: string;
  timestamp: string;
  num_readings: number;
}

interface Behavior {
  id: string;
  name: string;
}

const Train: React.FC = () => {
  const navigate = useNavigate();
  const [label, setLabel] = useState('');
  const [collecting, setCollecting] = useState(false);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [modelName, setModelName] = useState('');
  const [showSubmit, setShowSubmit] = useState(false);
  const [training, setTraining] = useState(false);
  const [message, setMessage] = useState('');
  const [readingCount, setReadingCount] = useState(0);
  const [featureVectorCount, setFeatureVectorCount] = useState(0);
  const [behaviors, setBehaviors] = useState<Behavior[]>([]);
  const [labelBehaviors, setLabelBehaviors] = useState<Record<string, string>>({});

  useEffect(() => {
    fetchStatus();
    fetchBehaviors();
    const interval = setInterval(fetchStatus, 2000);
    return () => clearInterval(interval);
  }, []);

  const fetchStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/train/status`);
      setCollecting(response.data.collecting);
      setSamples(response.data.samples);
      setReadingCount(response.data.reading_count || 0);
      setFeatureVectorCount(response.data.feature_vector_count || 0);
    } catch (error) {
      console.error('Failed to fetch training status:', error);
    }
  };

  const fetchBehaviors = async () => {
    try {
      const response = await axios.get(`${API_URL}/behaviors`);
      setBehaviors(response.data.behaviors || []);
    } catch (error) {
      console.error('Failed to fetch behaviors:', error);
    }
  };

  const startCollection = async () => {
    if (!label.trim()) {
      setMessage('Please enter a label for this sample');
      return;
    }

    try {
      await axios.post(`${API_URL}/train/collect`, { label: label.trim().toUpperCase() });
      setMessage(`Collecting sample for "${label.trim().toUpperCase()}"... Press Stop when done.`);
      setCollecting(true);
    } catch (error) {
      console.error('Failed to start collection:', error);
      setMessage('Failed to start collection');
    }
  };

  const stopCollection = async () => {
    try {
      await axios.post(`${API_URL}/train/stop`);
      setCollecting(false);
      setLabel('');
      setMessage('Sample collection stopped');
    } catch (error) {
      console.error('Failed to stop collection:', error);
    }
  };

  const clearSession = async () => {
    try {
      await axios.post(`${API_URL}/train/clear`);
      setSamples([]);
      setShowSubmit(false);
      setMessage('Training session cleared');
    } catch (error) {
      console.error('Failed to clear session:', error);
    }
  };

  const submitTraining = async () => {
    if (!modelName.trim()) {
      setMessage('Please enter a name for this model');
      return;
    }

    setTraining(true);
    setMessage('Training model... Please wait.');

    try {
      const response = await axios.post(`${API_URL}/train/submit`, {
        model_name: modelName.trim(),
        label_behaviors: labelBehaviors
      });

      if (response.data.success) {
        setMessage(`Model "${modelName}" trained successfully!`);
        setTimeout(() => {
          navigate('/models');
        }, 2000);
      }
    } catch (error: any) {
      console.error('Training failed:', error);
      setMessage(error.response?.data?.error || 'Training failed');
    }

    setTraining(false);
  };

  const getUniqueLabels = () => {
    const labels = new Set(samples.map(s => s.label));
    return Array.from(labels);
  };

  const getSubmitLabels = () => {
    const labels = getUniqueLabels();
    if (labels.length === 1 && !labels.includes('UNKNOWN')) {
      return [...labels, 'UNKNOWN'];
    }
    return labels;
  };

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Train New Model</h1>

      {message && (
        <div style={{
          padding: '10px 20px',
          background: '#0f3460',
          borderRadius: '5px',
          marginBottom: '20px'
        }}>
          {message}
        </div>
      )}

      {!showSubmit ? (
        <>
          <div className="collection-form">
            <h3>Collect Training Sample</h3>
            <p>Enter a label for what you want to detect (e.g., AIR, COFFEE, SMOKE)</p>

            <div className="form-group">
              <label>Sample Label:</label>
              <input
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="e.g., AIR, COFFEE, SMOKE"
                disabled={collecting}
              />
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                className="btn btn-primary"
                onClick={startCollection}
                disabled={collecting || !label.trim()}
              >
                {collecting ? 'Collecting...' : 'Collect Sample'}
              </button>
              {collecting && (
                <button className="btn btn-danger" onClick={stopCollection}>
                  Stop
                </button>
              )}
            </div>
          </div>

          {collecting && (
            <div className="collecting-indicator">
              <span className="pulse">&#128994;</span>
              Collecting sensor data... {readingCount} readings ({featureVectorCount} feature vectors)
              <br />
              <small style={{ color: '#888' }}>Press Stop when done. Min 10 readings needed.</small>
            </div>
          )}

          <div className="sample-list">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3>Collected Samples ({samples.length})</h3>
              {samples.length > 0 && (
                <button className="btn btn-danger" onClick={clearSession}>
                  Clear All
                </button>
              )}
            </div>

            {samples.length === 0 ? (
              <div className="empty-state">
                <div className="icon">&#128203;</div>
                <p>No samples collected yet. Start by collecting samples.</p>
              </div>
            ) : (
              <>
                {samples.map((sample, index) => (
                  <div key={index} className="sample-item">
                    <span className="sample-label">{sample.label}</span>
                    <span className="sample-time">
                      {new Date(sample.timestamp).toLocaleTimeString()} - {sample.num_readings} readings
                    </span>
                  </div>
                ))}

                <div style={{ marginTop: '15px' }}>
                  <p><strong>Labels collected:</strong> {getUniqueLabels().join(', ')}</p>
                  {getUniqueLabels().length >= 2 ? (
                    <p style={{ color: '#27ae60' }}>
                      Ready to train! You have {getUniqueLabels().length} different labels.
                    </p>
                  ) : getUniqueLabels().length === 1 ? (
                    <p style={{ color: '#3498db' }}>
                      Single-label mode: will detect {getUniqueLabels()[0]} vs unknown.
                      You can also add more labels for multi-class detection.
                    </p>
                  ) : null}
                </div>
              </>
            )}
          </div>

          {samples.length > 0 && getUniqueLabels().length >= 1 && (
            <button
              className="btn btn-success"
              onClick={() => setShowSubmit(true)}
              style={{ width: '100%', marginTop: '10px' }}
            >
              Submit Training Data
            </button>
          )}
        </>
      ) : (
        <div className="collection-form">
          <h3>Save Model</h3>
          <p>
            You've collected {samples.length} samples across {getUniqueLabels().length} label{getUniqueLabels().length !== 1 ? 's' : ''}:
            <br />
            <strong>{getUniqueLabels().join(', ')}</strong>
            {getUniqueLabels().length === 1 && (
              <span style={{ color: '#3498db' }}> (single-label mode: {getUniqueLabels()[0]} vs UNKNOWN)</span>
            )}
          </p>

          <div className="form-group">
            <label>Model Name:</label>
            <input
              type="text"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              placeholder="e.g., coffee_detector, air_quality"
              disabled={training}
            />
          </div>

          {behaviors.length > 0 && (
            <div style={{ marginTop: '15px', marginBottom: '15px' }}>
              <h4 style={{ marginBottom: '10px' }}>Assign Behaviors to Labels</h4>
              <p style={{ color: '#888', fontSize: '0.9em', marginBottom: '10px' }}>
                Choose what happens when each label is detected during prediction.
              </p>
              {getSubmitLabels().map(lbl => (
                <div key={lbl} className="form-group" style={{ marginBottom: '8px' }}>
                  <label>{lbl}:</label>
                  <select
                    value={labelBehaviors[lbl] || 'base'}
                    onChange={(e) => setLabelBehaviors(prev => ({ ...prev, [lbl]: e.target.value }))}
                    disabled={training}
                    style={{
                      width: '100%',
                      padding: '10px',
                      borderRadius: '5px',
                      border: '1px solid #333',
                      background: '#0f3460',
                      color: '#fff',
                      fontSize: '1em'
                    }}
                  >
                    {behaviors.map(b => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          )}

          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              className="btn btn-success"
              onClick={submitTraining}
              disabled={training || !modelName.trim()}
            >
              {training ? 'Training...' : 'Train Model'}
            </button>
            <button
              className="btn btn-secondary"
              onClick={() => setShowSubmit(false)}
              disabled={training}
            >
              Back
            </button>
          </div>

          {training && (
            <div className="collecting-indicator">
              <span className="pulse">&#128736;</span>
              Training model... Please wait.
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default Train;
