import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface Model {
  name: string;
  labels: string[];
}

interface PredictionResult {
  label: string | null;
  confidence: number;
  timestamp: number;
}

const Predict: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [models, setModels] = useState<Model[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>('');
  const [predictionActive, setPredictionActive] = useState(false);
  const [prediction, setPrediction] = useState<PredictionResult>({
    label: null,
    confidence: 0,
    timestamp: 0
  });
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchModels();
    const preselectedModel = searchParams.get('model');
    if (preselectedModel) {
      setSelectedModel(preselectedModel);
    }
  }, [searchParams]);

  useEffect(() => {
    let interval: NodeJS.Timeout | null = null;

    if (predictionActive) {
      interval = setInterval(fetchPredictionStatus, 1000);
    }

    return () => {
      if (interval) clearInterval(interval);
    };
  }, [predictionActive]);

  const fetchModels = async () => {
    try {
      const response = await axios.get(`${API_URL}/models`);
      setModels(response.data.models);
    } catch (error) {
      console.error('Failed to fetch models:', error);
      setMessage('Failed to load models');
    }
    setLoading(false);
  };

  const fetchPredictionStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/predict/status`);
      setPredictionActive(response.data.active);
      if (response.data.prediction) {
        setPrediction(response.data.prediction);
      }
    } catch (error) {
      console.error('Failed to fetch prediction status:', error);
    }
  };

  const startPrediction = async () => {
    if (!selectedModel) {
      setMessage('Please select a model first');
      return;
    }

    try {
      await axios.post(`${API_URL}/predict/start`, {
        model_name: selectedModel
      });
      setPredictionActive(true);
      setMessage(`Started prediction with model "${selectedModel}"`);
    } catch (error: any) {
      console.error('Failed to start prediction:', error);
      setMessage(error.response?.data?.error || 'Failed to start prediction');
    }
  };

  const stopPrediction = async () => {
    try {
      await axios.post(`${API_URL}/predict/stop`);
      setPredictionActive(false);
      setMessage('Prediction stopped');
    } catch (error) {
      console.error('Failed to stop prediction:', error);
    }
  };

  const getPredictionColor = (label: string | null) => {
    if (!label) return '#888';
    if (label.toUpperCase() === 'AIR') return '#27ae60';
    return '#e94560';
  };

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Real-Time Prediction</h1>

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

      {loading ? (
        <div className="collecting-indicator">
          <span className="pulse">&#9203;</span>
          Loading models...
        </div>
      ) : models.length === 0 ? (
        <div className="empty-state">
          <div className="icon">&#128194;</div>
          <p>No models available. Train a model first!</p>
          <Link to="/train" className="btn btn-primary">
            Train New Model
          </Link>
        </div>
      ) : (
        <>
          <div className="collection-form">
            <h3>Select Model</h3>
            <div className="form-group">
              <label>Model:</label>
              <select
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                disabled={predictionActive}
                style={{
                  padding: '12px',
                  border: '2px solid #0f3460',
                  borderRadius: '5px',
                  background: '#16213e',
                  color: '#eaeaea',
                  fontSize: '1em',
                  width: '100%'
                }}
              >
                <option value="">Select a model...</option>
                {models.map((model) => (
                  <option key={model.name} value={model.name}>
                    {model.name} ({model.labels.join(', ')})
                  </option>
                ))}
              </select>
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              {!predictionActive ? (
                <button
                  className="btn btn-success"
                  onClick={startPrediction}
                  disabled={!selectedModel}
                >
                  Start Prediction
                </button>
              ) : (
                <button className="btn btn-danger" onClick={stopPrediction}>
                  Stop Prediction
                </button>
              )}
            </div>
          </div>

          {predictionActive && (
            <>
              <div className="status status-predicting" style={{ textAlign: 'center' }}>
                <span className="pulse">&#128994;</span> Predicting with {selectedModel}
              </div>

              <div className="prediction-display">
                {prediction.label ? (
                  <>
                    <div
                      className="prediction-label"
                      style={{ color: getPredictionColor(prediction.label) }}
                    >
                      {prediction.label}
                    </div>
                    <div className="prediction-confidence">
                      Confidence: {(prediction.confidence * 100).toFixed(1)}%
                    </div>
                    {prediction.timestamp > 0 && (
                      <div style={{ color: '#888', marginTop: '10px', fontSize: '0.9em' }}>
                        Last update: {new Date(prediction.timestamp * 1000).toLocaleTimeString()}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="collecting-indicator">
                    <span className="pulse">&#128203;</span>
                    Collecting initial readings...
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
};

export default Predict;
