// ============================================================
// Blast YouTube AI Agent — Core Data Models
// ============================================================

export interface User {
  _id: string;
  email: string;
  displayName: string;
  avatarUrl: string;
  googleId: string;
  createdAt: string;
  updatedAt: string;
}

export interface Channel {
  _id: string;
  userId: string;
  youtubeChannelId: string;
  title: string;
  description: string;
  thumbnailUrl: string;
  country: string;
  niche: string;
  subscriberCount: number;
  videoCount: number;
  viewCount: number;
}

export interface Topic {
  _id: string;
  channelId: string;
  source: 'youtube_trending' | 'google_trends' | 'manual';
  title: string;
  keywords: string[];
  score: number;
  rawData: any;
  status: 'new' | 'selected' | 'rejected' | 'used';
  createdAt: string;
}

export interface Script {
  _id: string;
  topicId: string;
  status: 'draft' | 'generated' | 'approved' | 'rejected';
  outline: ScriptSection[];
  scriptText: string;
  durationEstimateSec: number;
  titles: string[];
  description: string;
  tags: string[];
  createdAt: string;
}

export interface ScriptSection {
  name: string;
  timestamp: string;
  content: string;
}

export interface Asset {
  _id: string;
  scriptId: string;
  type: 'audio' | 'video' | 'thumbnail' | 'subtitle';
  url: string;
  meta: any;
  createdAt: string;
}

export interface Video {
  _id: string;
  channelId: string;
  youtubeVideoId: string;
  scriptId: string;
  title: string;
  description: string;
  thumbnailUrl: string;
  tags: string[];
  status: 'draft' | 'rendering' | 'rendered' | 'uploading' | 'published' | 'failed';
  publishedAt: string;
  fileUrl: string;
  views: number;
  likes: number;
  comments: number;
}

export interface AnalyticsDailyChannel {
  _id: string;
  channelId: string;
  date: string;
  views: number;
  watchTimeMinutes: number;
  subscribersGained: number;
  subscribersLost: number;
  estimatedRevenue: number;
}

export interface AnalyticsDailyVideo {
  _id: string;
  videoId: string;
  date: string;
  views: number;
  watchTimeMinutes: number;
  avgViewDurationSeconds: number;
  likes: number;
  comments: number;
  shares: number;
  impressions: number;
  ctr: number;
}

export interface VoiceSession {
  _id: string;
  userId: string;
  startedAt: string;
  endedAt: string;
  mode: 'active' | 'sleep';
  lastCommandText: string;
}

export interface PipelineStatus {
  _id: string;
  status: 'idle' | 'running' | 'completed' | 'failed';
  currentStep: string;
  steps: PipelineStep[];
  startedAt: string;
  completedAt: string;
}

export interface PipelineStep {
  name: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped';
  message: string;
  startedAt: string;
  completedAt: string;
}

export interface VoiceCommand {
  text: string;
  action: string;
  targetChannel: string;
  message: string;
  timestamp: string;
  confidence?: number;
  executionStatus?: 'success' | 'failed' | 'pending';
}

export interface KpiData {
  label: string;
  value: number;
  change: number;
  changeType: 'up' | 'down' | 'neutral';
  icon: string;
  color: string;
}

export interface AnalyticsOverview {
  totalViews: number;
  watchTimeHours: number;
  subscribers: number;
  estimatedRevenue: number;
  viewsChange: number;
  watchTimeChange: number;
  subscribersChange: number;
  revenueChange: number;
  dailyData: AnalyticsDailyChannel[];
}

// ============================================================
// Earnings & Monetization Models
// ============================================================

export interface EarningsOverview {
  totalRevenue: number;
  totalRevenueINR: number;
  monthlyRevenue: number;
  monthlyRevenueINR: number;
  todayRevenue: number;
  todayRevenueINR: number;
  estimatedPayout: number;
  estimatedPayoutINR: number;
  payoutDate: string;
  cpm: number;
  rpm: number;
  totalImpressions: number;
  totalMonetizedPlaybacks: number;
  revenueChange: number;
  cpmChange: number;
  rpmChange: number;
  monthlyGoal: number;
  monthlyGoalProgress: number;
  adSenseConnected: boolean;
  lastSyncedAt: string;
}

export interface VideoEarnings {
  videoId: string;
  title: string;
  publishedAt: string;
  views: number;
  estimatedRevenue: number;
  estimatedRevenueINR: number;
  cpm: number;
  rpm: number;
  impressions: number;
  monetizedPlaybacks: number;
  adTypes: string[];
}

export interface PayoutRecord {
  _id: string;
  amount: number;
  amountINR: number;
  date: string;
  status: 'paid' | 'pending' | 'processing';
  method: string;
  reference: string;
}

export interface RevenueSource {
  source: string;
  amount: number;
  percentage: number;
  color: string;
  icon: string;
}

export interface MonthlyRevenue {
  month: string;
  year: number;
  revenue: number;
  revenueINR: number;
  views: number;
  cpm: number;
  rpm: number;
  videosPublished: number;
}

export interface DailyRevenue {
  date: string;
  revenue: number;
  revenueINR: number;
  views: number;
  impressions: number;
}
