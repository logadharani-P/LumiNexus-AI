import { type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { AIAssistant } from "./components/AIAssistant";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { MunicipalAudit } from "./pages/municipal/Audit";
import { MunicipalComplaints } from "./pages/municipal/Complaints";
import { MunicipalDashboard } from "./pages/municipal/Dashboard";
import { MunicipalEmployees } from "./pages/municipal/Employees";
import { MunicipalLeave } from "./pages/municipal/Leave";
import { MunicipalTasks } from "./pages/municipal/Tasks";
import { CitizenComplaints } from "./pages/citizen/Complaints";
import { CitizenDashboard } from "./pages/citizen/Dashboard";
import { CitizenReport } from "./pages/citizen/Report";
import { DataImport } from "./pages/municipal/DataImport";
import { Landing } from "./pages/Landing";
import { Login } from "./pages/Login";
import { EmployeeTasks } from "./pages/employee/Tasks";
import { EmployeeLeave } from "./pages/employee/Leave";
import { Register } from "./pages/Register";
import { Settings } from "./pages/Settings";
import type { Role } from "./types";

function homeFor(role: Role): string {
  if (role === "citizen") return "/citizen";
  if (role === "employee") return "/employee/tasks";
  return "/municipal";
}

function Protected({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-night-900">
        <Spinner className="h-8 w-8 text-brand-400" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return children;
}

function GlobalAI() {
  const { user } = useAuth();
  if (!user) return null;
  return <AIAssistant />;
}

export default function App() {
  return (
    <>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route
          element={
            <Protected roles={["citizen"]}>
              <Layout />
            </Protected>
          }
        >
          <Route path="/citizen" element={<CitizenDashboard />} />
          <Route path="/citizen/report" element={<CitizenReport />} />
          <Route path="/citizen/complaints" element={<CitizenComplaints />} />
        </Route>

        <Route
          element={
            <Protected roles={["employee"]}>
              <Layout />
            </Protected>
          }
        >
          <Route path="/employee/tasks" element={<EmployeeTasks />} />
          <Route path="/employee/leave" element={<EmployeeLeave />} />
        </Route>

        <Route
          element={
            <Protected roles={["municipal"]}>
              <Layout />
            </Protected>
          }
        >
          <Route path="/municipal" element={<MunicipalDashboard />} />
          <Route path="/municipal/complaints" element={<MunicipalComplaints />} />
          <Route path="/municipal/tasks" element={<MunicipalTasks />} />
          <Route path="/municipal/employees" element={<MunicipalEmployees />} />
          <Route path="/municipal/leave" element={<MunicipalLeave />} />
          <Route path="/municipal/audit" element={<MunicipalAudit />} />
<Route path="/municipal/data-import" element={<DataImport />} />
          </Route>

          <Route
            element={
              <Protected roles={["citizen", "employee", "municipal"]}>
                <Layout />
              </Protected>
            }
          >
            <Route path="/settings" element={<Settings />} />
          </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <GlobalAI />
    </>
  );
}