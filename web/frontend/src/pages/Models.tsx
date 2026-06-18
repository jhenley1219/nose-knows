import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || '/api';

interface Model {
  name: string;
  created: string;
  labels: string[];
  num_samples: number | string;
  train_accuracy?: number;
  val_accuracy?: number;
}

const Models: React.FC = () => {
  const navigate = useNavigate();
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState('');

  useEffect(() => {
    fetchModels();
  }, []);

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

  const deleteModel = async (modelName: string) => {
    if (!window.confirm(`Are you sure you want to delete model "${modelName}"?`)) {
      return;
    }

    try {
      await axios.delete(`${API_URL}/models/${modelName}`);
      setMessage(`Model "${modelName}" deleted`);
      fetchModels();
    } catch (error) {
      console.error('Failed to delete model:', error);
      setMessage('Failed to delete model');
    }
  };

  const selectModel = (modelName: string) => {
    navigate(`/predict?model=${encodeURIComponent(modelName)}`);
  };

  const formatDate = (dateString: string) => {
    if (dateString === 'Unknown') return dateString;
    try {
      return new Date(dateString).toLocaleString();
    } catch {
      return dateString;
    }
  };

  return (
    <div className="page">
      <Link to="/" className="back-link">&larr; Back to Home</Link>
      <h1>Trained Models</h1>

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
          <p>No models found. Train your first model!</p>
          <button className="btn btn-primary" onClick={() => navigate('/train')}>
            Train New Model
          </button>
        </div>
      ) : (
        <>
          <p>You have {models.length} trained model{models.length !== 1 ? 's' : ''}:</p>

          <div className="model-list">
            {models.map((model) => (
              <div key={model.name} className="model-card">
                <h3>{model.name}</h3>
                <div className="meta">
                  Created: {formatDate(model.created)}
                </div>
                <div className="meta">
                  Samples: {model.num_samples}
                </div>
                {model.train_accuracy !== undefined && (
                  <div className="meta">
                    Training Accuracy: {(model.train_accuracy * 100).toFixed(1)}%
                  </div>
                )}
                {model.val_accuracy !== undefined && (
                  <div className="meta">
                    Validation Accuracy: {(model.val_accuracy * 100).toFixed(1)}%
                  </div>
                )}
                <div className="labels">
                  {model.labels.map((label) => (
                    <span key={label} className="label-tag">
                      {label}
                    </span>
                  ))}
                </div>
                <div className="model-actions">
                  <button
                    className="btn btn-primary"
                    onClick={() => selectModel(model.name)}
                  >
                    Use for Prediction
                  </button>
                  <button
                    className="btn btn-danger"
                    onClick={() => deleteModel(model.name)}
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>

          <button
            className="btn btn-secondary"
            onClick={() => navigate('/train')}
            style={{ marginTop: '20px' }}
          >
            Train New Model
          </button>
        </>
      )}
    </div>
  );
};

export default Models;
