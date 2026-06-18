import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Home from './pages/Home';
import Train from './pages/Train';
import Models from './pages/Models';
import LEDControl from './pages/LEDControl';
import Behaviors from './pages/Behaviors';
import Settings from './pages/Settings';
import ManualControls from './pages/ManualControls';
import ClaudeAI from './pages/ClaudeAI';
import './App.css';

function App() {
  return (
    <Router>
      <div className="app">
        <header className="app-header">
          <h1>BME688 Sniffer</h1>
          <p>Gas Detection System</p>
        </header>
        <main className="app-main">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/train" element={<Train />} />
            <Route path="/models" element={<Models />} />
            <Route path="/led" element={<LEDControl />} />
            <Route path="/behaviors" element={<Behaviors />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/controls" element={<ManualControls />} />
            <Route path="/claude" element={<ClaudeAI />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;
