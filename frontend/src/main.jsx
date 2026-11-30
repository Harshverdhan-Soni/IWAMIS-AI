import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fortawesome/fontawesome-free/css/all.min.css'   // same icon set as the WAMIS sidebar (FA5 class names work in FA6)
import App from './App.jsx'
import './theme.css'
createRoot(document.getElementById('root')).render(<App />)
