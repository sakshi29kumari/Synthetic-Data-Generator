import React from 'react';

export default function Header() {
  return (
    <header style={{
      borderBottom: '1px solid var(--border)',
      padding: '24px 0',
      marginBottom: '12px'
    }}>
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '16px',
        flexWrap: 'wrap'
      }}>
        {/* Medical/Pharma Logo Icon */}
        <div style={{
          background: 'linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%)',
          width: '52px',
          height: '52px',
          borderRadius: 'var(--radius-md)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: 'var(--shadow-md)'
        }}>
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M4.5 10.5C3.67 10.5 3 11.17 3 12C3 12.83 3.67 13.5 4.5 13.5C5.33 13.5 6 12.83 6 12C6 11.17 5.33 10.5 4.5 10.5ZM19.5 10.5C18.67 10.5 18 11.17 18 12C18 12.83 18.67 13.5 19.5 13.5C20.33 13.5 21 12.83 21 12C21 11.17 20.33 10.5 19.5 10.5ZM12 4.5C11.17 4.5 10.5 5.17 10.5 6C10.5 6.83 11.17 7.5 12 7.5C12.83 7.5 13.5 6.83 13.5 6C13.5 5.17 12.83 4.5 12 4.5ZM12 16.5C11.17 16.5 10.5 17.17 10.5 18C10.5 18.83 11.17 19.5 12 19.5C12.83 19.5 13.5 18.83 13.5 18C13.5 17.17 12.83 16.5 12 16.5ZM12 9C10.34 9 9 10.34 9 12C9 13.66 10.34 15 12 15C13.66 15 15 13.66 15 12C15 10.34 13.66 9 12 9Z" fill="white" stroke="white" strokeWidth="1"/>
          </svg>
        </div>
        
        <div>
          <h1 style={{
            fontSize: '1.85rem',
            margin: 0,
            letterSpacing: '-0.5px',
            color: 'var(--text-primary)',
            fontFamily: 'var(--font-heading)',
            fontWeight: 700
          }}>
            Synthetic Pharma Data Generator
          </h1>
          <p style={{
            fontSize: '0.95rem',
            color: 'var(--text-secondary)',
            margin: '4px 0 0 0',
            fontWeight: 400
          }}>
            Generate realistic synthetic pharma commercial datasets using AI.
          </p>
        </div>
      </div>
    </header>
  );
}
