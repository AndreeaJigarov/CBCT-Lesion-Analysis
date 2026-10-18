import { uploadFiles } from './api/api'
import './App.css'
import FileDrop from './components/cbctFiles'

function App() {

  return (
    <>
      <FileDrop onFiles={(files) => uploadFiles(files)} />
    </>
  )
}

export default App
