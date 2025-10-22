import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export function formatDate(date) {
  if (!date) return '';
  return new Date(date).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  });
}

export function getSeverityColor(severity) {
  const colors = {
    CRITICAL: 'text-red-600 bg-red-50 border-red-200',
    HIGH: 'text-orange-600 bg-orange-50 border-orange-200',
    MEDIUM: 'text-yellow-600 bg-yellow-50 border-yellow-200',
    LOW: 'text-blue-600 bg-blue-50 border-blue-200',
    INFORMATIONAL: 'text-gray-600 bg-gray-50 border-gray-200'
  };
  return colors[severity] || colors.LOW;
}

export function getStatusColor(status) {
  const colors = {
    NEW: 'text-blue-600 bg-blue-50',
    CONFIRMED: 'text-purple-600 bg-purple-50',
    FALSE_POSITIVE: 'text-gray-600 bg-gray-50',
    DUPLICATE: 'text-gray-600 bg-gray-50',
    FIXING: 'text-yellow-600 bg-yellow-50',
    FIXED: 'text-green-600 bg-green-50',
    VERIFIED_FIXED: 'text-emerald-600 bg-emerald-50'
  };
  return colors[status] || colors.NEW;
}