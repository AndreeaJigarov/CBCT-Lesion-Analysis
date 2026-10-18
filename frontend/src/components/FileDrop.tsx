import React, { useRef, useState } from "react";
import './FileDrop.css'

type Props = { onFiles: (files: File[]) => void };

function FileDrop({ onFiles }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState<boolean>(false);
  
  const inputFromUser = () => inputRef.current?.click();

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    if (files.length) onFiles(files);
    e.target.value = ''
  }

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault(); // otherwise the browser opens the file
    setDragging(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length) onFiles(files);
  };

  return (
    <div 
      className={`drop-file-box ${dragging ? "dragging" : ""}`} 
      onClick={inputFromUser}
      role="button"
      onKeyDown={(e) => e.key == 'Enter' && inputFromUser()}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
    >
      <h1 className="drop-title">Press to drop CBCT files here!</h1>
      <p>NIfTI (.nii, .nii.gz)</p>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".nii,.nii.gz,.nrrd,.dcm"
        hidden
        onChange={handleChange}
      />
    </div>
  )
}

export default FileDrop