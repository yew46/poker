import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import UsernamePage from './pages/UsernamePage';
import LobbyPage from './pages/LobbyPage';
import TablePage from './pages/TablePage';
import useGameStore from './store/useGameStore';

function ProtectedRoute({ children }) {
  const { username } = useGameStore();

  console.log('ProtectedRoute checking username:', username);

  if (!username) {
    console.log('No username, redirecting to /');
    return <Navigate to="/" replace />;
  }

  return children;
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<UsernamePage />} />
        <Route
          path="/lobby"
          element={
            <ProtectedRoute>
              <LobbyPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/table/:tableId"
          element={
            <ProtectedRoute>
              <TablePage />
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
