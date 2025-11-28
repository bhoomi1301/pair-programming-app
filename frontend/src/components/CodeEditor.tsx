import CodeMirror from '@uiw/react-codemirror';
import { python } from '@codemirror/lang-python';
import { dracula } from '@uiw/codemirror-theme-dracula';
import { useCallback } from 'react';

interface CodeEditorProps {
  code: string;
  onChange: (code: string) => void;
  readOnly?: boolean;
  height?: string;
}

export function CodeEditor({
  code,
  onChange,
  readOnly = false,
  height = '100%'
}: CodeEditorProps) {
  const handleChange = useCallback((value: string) => {
    onChange(value);
  }, [onChange]);

  return (
    <div
      style={{
        width: '100%',
        height,
        border: '1px solid #e2e8f0',
        borderRadius: 4,
        overflow: 'hidden',
        backgroundColor: '#fff',
      }}
    >
      <CodeMirror
        value={code}
        height="100%"
        extensions={[
          python(),
        ]}
        theme={dracula}
        onChange={handleChange}
        readOnly={readOnly}
      />
    </div>
  );
}
