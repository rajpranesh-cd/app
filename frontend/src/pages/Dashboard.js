import React, { useEffect, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Link } from 'react-router-dom';
import api from '../lib/axios';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Activity, AlertTriangle, FileText, FolderKanban, TrendingUp } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Legend } from 'recharts';
import DashboardLayout from '../components/layouts/DashboardLayout';

const Dashboard = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const response = await api.get('/dashboard/stats');
      setStats(response.data);
    } catch (error) {
      console.error('Failed to load stats:', error);
    } finally {
      setLoading(false);
    }
  };

  const SEVERITY_COLORS = {
    critical: '#dc2626',
    high: '#ea580c',
    medium: '#facc15',
    low: '#3b82f6',
    informational: '#6b7280'
  };

  const severityData = stats ? [
    { name: 'Critical', value: stats.severity_breakdown.critical, color: SEVERITY_COLORS.critical },
    { name: 'High', value: stats.severity_breakdown.high, color: SEVERITY_COLORS.high },
    { name: 'Medium', value: stats.severity_breakdown.medium, color: SEVERITY_COLORS.medium },
    { name: 'Low', value: stats.severity_breakdown.low, color: SEVERITY_COLORS.low },
    { name: 'Info', value: stats.severity_breakdown.informational, color: SEVERITY_COLORS.informational },
  ].filter(item => item.value > 0) : [];

  const statusData = stats && stats.status_distribution ? Object.entries(stats.status_distribution).map(([key, value]) => ({
    status: key.replace('_', ' '),
    count: value
  })) : [];

  if (loading) {
    return (
      <DashboardLayout>
        <div className="flex items-center justify-center h-64">
          <div className="text-gray-500">Loading...</div>
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout>
      <div className="space-y-8" data-testid="dashboard">
        <div>
          <h1 className="text-3xl font-bold text-gray-900" style={{ fontFamily: 'Space Grotesk, sans-serif' }}>
            Welcome back, {user?.first_name}!
          </h1>
          <p className="text-gray-600 mt-2">Here's an overview of your penetration testing activities</p>
        </div>

        {/* Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <Card data-testid="active-projects-card">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-gray-600">Active Projects</CardTitle>
              <FolderKanban className="h-4 w-4 text-blue-600" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold text-gray-900">{stats?.active_projects || 0}</div>
              <p className="text-xs text-gray-500 mt-1">Currently in progress</p>
            </CardContent>
          </Card>

          <Card data-testid="total-vulnerabilities-card">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-gray-600">Total Vulnerabilities</CardTitle>
              <AlertTriangle className="h-4 w-4 text-orange-600" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold text-gray-900">{stats?.total_vulnerabilities || 0}</div>
              <p className="text-xs text-gray-500 mt-1">Across all projects</p>
            </CardContent>
          </Card>

          <Card data-testid="critical-findings-card">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-gray-600">Critical Findings</CardTitle>
              <AlertTriangle className="h-4 w-4 text-red-600" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold text-red-600">{stats?.critical_findings || 0}</div>
              <p className="text-xs text-gray-500 mt-1">Requiring immediate attention</p>
            </CardContent>
          </Card>

          <Card data-testid="reports-generated-card">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-gray-600">Reports Generated</CardTitle>
              <FileText className="h-4 w-4 text-green-600" />
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold text-gray-900">{stats?.reports_generated || 0}</div>
              <p className="text-xs text-gray-500 mt-1">This month</p>
            </CardContent>
          </Card>
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Vulnerabilities by Severity</CardTitle>
              <CardDescription>Distribution of findings across severity levels</CardDescription>
            </CardHeader>
            <CardContent>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={severityData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {severityData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Project Status Distribution</CardTitle>
              <CardDescription>Current status of all projects</CardDescription>
            </CardHeader>
            <CardContent>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={statusData}>
                  <XAxis dataKey="status" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="count" fill="#3b82f6" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </div>

        {/* Quick Actions */}
        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
            <CardDescription>Get started with common tasks</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-4">
            <Link to="/projects/new">
              <Button data-testid="new-project-button">
                <FolderKanban className="w-4 h-4 mr-2" />
                New Project
              </Button>
            </Link>
            <Link to="/projects">
              <Button variant="outline" data-testid="view-projects-button">
                View All Projects
              </Button>
            </Link>
          </CardContent>
        </Card>

        {/* Recent Activity */}
        {stats?.recent_activity && stats.recent_activity.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Recent Activity</CardTitle>
              <CardDescription>Latest actions across your projects</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {stats.recent_activity.slice(0, 10).map((activity, index) => (
                  <div key={index} className="flex items-start space-x-4 text-sm">
                    <Activity className="w-4 h-4 text-blue-600 mt-0.5" />
                    <div className="flex-1">
                      <p className="text-gray-900">{activity.action.replace('_', ' ')}</p>
                      <p className="text-gray-500 text-xs">{new Date(activity.created_at).toLocaleString()}</p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
};

export default Dashboard;