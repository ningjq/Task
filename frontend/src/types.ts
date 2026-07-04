export type Member = {
  // 这些类型对应后端返回的 JSON 字段。
  // TypeScript 会根据它们检查我们有没有写错字段名。
  id: number;
  username: string;
  real_name: string;
  email?: string | null;
  role: string;
  status: string;
  version: number;
  deleted_at?: string | null;
};

export type Project = {
  // Project 对应后端 ProjectOut。
  id: number;
  display_no?: string | null;
  name: string;
  owner_id: number;
  status: string;
  description?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  custom_field_value: Record<string, unknown>;
  version: number;
  deleted_at?: string | null;
};

export type FieldType = "text" | "textarea" | "number" | "boolean" | "date" | "select" | "multi_select" | "member";

export type FieldDefinition = {
  // FieldDefinition 对应后端 field_definitions 表。
  // 它决定自定义字段在前端显示成什么控件，以及保存时怎么校验。
  id: number;
  table_key: string;
  field_key: string;
  label: string;
  field_source_type: string;
  type: FieldType;
  required: boolean;
  visible: boolean;
  editable: boolean;
  sort_order: number;
  options?: string[] | null;
  view_role_ids?: string[] | null;
  edit_role_ids?: string[] | null;
  linked_rule?: Record<string, unknown> | null;
  version: number;
};

export type FieldUpdateResult = {
  // 修改字段类型时，后端可能返回 warning 提醒旧数据被替换。
  field: FieldDefinition;
  warning?: string | null;
};

export type Requirement = {
  // Requirement 对应需求列表里的单条数据。
  id: number;
  project_id: number;
  display_no?: string | null;
  title: string;
  life_cycle_status: string;
  owner_id: number;
  priority: string;
  due_at?: string | null;
  progress: number;
  estimated_hours: string;
  actual_hours: string;
  version: number;
  is_overdue: boolean;
  risk_reasons: string[];
  deleted_at?: string | null;
};

export type Task = {
  // Task 对应任务列表里的单条数据。
  id: number;
  project_id: number;
  requirement_id: number;
  display_no?: string | null;
  title: string;
  owner_id: number;
  status: string;
  priority: string;
  progress: number;
  estimated_hours: string;
  actual_hours: string;
  version: number;
  is_overdue: boolean;
  risk_reasons: string[];
  deleted_at?: string | null;
};

export type Dashboard = {
  // 工作台统计数据。
  project_count: number;
  requirement_count: number;
  task_count: number;
  overdue_count: number;
  actual_hours: string;
};

export type MemberReport = {
  member_id: number;
  real_name: string;
  actual_hours: string;
  task_count: number;
};

export type ProjectReport = {
  project_id: number;
  name: string;
  actual_hours: string;
  task_count: number;
};

export type OperationLog = {
  id: number;
  table_name: string;
  record_id: number;
  operate_type: string;
  before_data: Record<string, unknown>;
  after_data: Record<string, unknown>;
  operate_user_id: number | null;
  created_at: string;
  delete_batch_id: string | null;
};
