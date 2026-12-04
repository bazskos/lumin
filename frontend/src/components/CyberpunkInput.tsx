import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import './CyberpunkInput.css';

interface CyberpunkInputProps {
  label: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => void;
  type?: 'text' | 'password' | 'textarea' | 'select'; 
  placeholder?: string;
  children?: React.ReactNode;
  required?: boolean;
}

const CyberpunkInput: React.FC<CyberpunkInputProps> = ({
  label,
  value,
  onChange,
  type = 'text',
  placeholder = '',
  children,
  required = false,
}) => {
  const [showPassword, setShowPassword] = useState(false);
  const isPassword = type === 'password';

  return (
    <div className="cp-wrapper">
      <div className="cp-bg-layer cp-glow"></div>
      <div className="cp-bg-layer cp-darkBg"></div>
      <div className="cp-bg-layer cp-darkBg"></div>
      <div className="cp-bg-layer cp-white"></div>
      <div className="cp-bg-layer cp-border"></div>

      <div className="cp-input-box">
        <label className="cp-label">{label}</label>
        
        {type === 'textarea' ? (
          <textarea
            className="cp-field"
            value={value}
            onChange={onChange}
            placeholder={placeholder}
            required={required}
          />
        ) : type === 'select' ? (
          <select
            className="cp-field"
            value={value}
            onChange={onChange}
            required={required}
          >
            {children}
          </select>
        ) : (
          <>
            <input
              type={isPassword && showPassword ? 'text' : type}
              className={isPassword ? 'cp-field cp-field-password' : 'cp-field'}
              value={value}
              onChange={onChange}
              placeholder={placeholder}
              required={required}
            />
            {isPassword && (
              <button
                type="button"
                className="cp-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Jelszó elrejtése' : 'Jelszó megjelenítése'}
                title={showPassword ? 'Jelszó elrejtése' : 'Jelszó megjelenítése'}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default CyberpunkInput;