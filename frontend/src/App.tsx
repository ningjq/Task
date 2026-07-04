import {
  Activity,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  FolderKanban,
  ListChecks,
  MoreVertical,
  Moon,
  Play,
  RefreshCw,
  RotateCcw,
  ScrollText,
  Sun,
  Trash2,
  Users,
} from "lucide-react";
import { Children, FormEvent, isValidElement, useEffect, useMemo, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { deleteData, getData, postData, putData } from "./api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table as ShadTable, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import type { Dashboard, FieldDefinition, FieldType, FieldUpdateResult, Member, MemberReport, OperationLog, Project, ProjectReport, Requirement, Task } from "./types";

type Page = "dashboard" | "projects" | "requirements" | "tasks" | "members" | "logs" | "reports";

const navItems: Array<{ id: Page; label: string; icon: typeof Activity }> = [
  { id: "dashboard", label: "工作台", icon: Activity },
  { id: "projects", label: "项目管理", icon: FolderKanban },
  { id: "requirements", label: "需求管理", icon: ClipboardList },
  { id: "tasks", label: "任务管理", icon: ListChecks },
  { id: "members", label: "成员管理", icon: Users },
  { id: "logs", label: "操作日志", icon: ScrollText },
  { id: "reports", label: "统计报表", icon: BarChart3 },
];

type FieldDraft = {
  // 新增字段弹窗里的临时数据。
  // linkedRule 用来保存不同字段类型自己的配置，例如数字精度、日期格式、开关文案。
  label: string;
  type: FieldType;
  options: string;
  linkedRule: Record<string, unknown>;
};

type FieldEditDraft = FieldDraft & {
  visible: boolean;
  required: boolean;
};

type SelectBoxOption = {
  value: string;
  label: ReactNode;
};

type ProjectTableColumn = {
  id: string;
  header: ReactNode;
  cell: (project: Project) => ReactNode;
  defaultWidth: number;
};

type ProjectColumnDraft = {
  id: string;
  label: string;
  type: FieldType;
};

export function App() {
  // page 控制当前显示哪个页面。点击左侧菜单时会改变它。
  const [page, setPageState] = useState<Page>(() => {
    // 刷新页面后仍停留在刷新前的模块。
    // localStorage 里如果没有保存过页面，就默认进工作台。
    const savedPage = localStorage.getItem("pm_page") as Page | null;
    return savedPage && navItems.some((item) => item.id === savedPage) ? savedPage : "dashboard";
  });
  // theme 控制明暗主题，最终会写到 document.documentElement.dataset.theme。
  const [theme, setThemeState] = useState<"light" | "dark">(() => {
    // 主题也保存到本地，避免刷新后浅色/深色被重置。
    const savedTheme = localStorage.getItem("pm_theme");
    return savedTheme === "dark" ? "dark" : "light";
  });
  // loading 用来控制刷新图标旋转；error 用来展示接口错误。
  const [loading, setLoading] = useState(false);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  // 下面这些 state 保存从后端接口拿回来的列表数据。
  // React state 一变化，页面会自动重新渲染。
  const [members, setMembers] = useState<Member[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState<string | null>(null);
  // currentUser 保存当前模拟登录用户。前端用它决定是否显示管理员按钮。
  const [currentUser, setCurrentUser] = useState<Member | null>(null);
  const [selectedUserId, setSelectedUserId] = useState(() => localStorage.getItem("pm_user_id") ?? "1");

  async function loadAll() {
    // 统一加载页面需要的所有基础数据。
    // Promise.all 可以让多个请求并行发出，比一个个等更快。
    setLoading(true);
    setError(null);
    try {
      await loadAllWithCurrentUser();
    } catch (err) {
      if (isRequest404(err)) {
        // 本地模拟登录用户可能是已经被清理的测试账号。
        // 遇到 404 时自动回退到系统管理员，再重新加载一次页面数据。
        localStorage.setItem("pm_user_id", "1");
        setSelectedUserId("1");
        try {
          await loadAllWithCurrentUser();
          return;
        } catch (retryErr) {
          setError(retryErr instanceof Error ? retryErr.message : "加载失败，请确认后端已启动。");
          return;
        }
      }
      // 这里捕获请求失败，比如后端没启动、接口报错等。
      setError(err instanceof Error ? err.message : "加载失败，请确认后端已启动。");
    } finally {
      setLoading(false);
    }
  }

  async function loadAllWithCurrentUser() {
    const [me, dash, memberList, projectList, requirementList, taskList] = await Promise.all([
      getData<Member>("/api/v1/members/me"),
      getData<Dashboard>("/api/v1/reports/dashboard"),
      getData<Member[]>("/api/v1/members"),
      getData<Project[]>("/api/v1/projects?include_deleted=true"),
      getData<Requirement[]>("/api/v1/requirements?include_deleted=true"),
      getData<Task[]>("/api/v1/tasks?include_deleted=true"),
    ]);
    setCurrentUser(me);
    setDashboard(dash);
    setMembers(memberList);
    setProjects(projectList);
    setRequirements(requirementList);
    setTasks(taskList);
    setSelectedUserId(String(me.id));
    localStorage.setItem("pm_user_id", String(me.id));
  }

  useEffect(() => {
    // theme 变化时，把主题写到 HTML 根节点，CSS 通过 [data-theme="dark"] 生效。
    document.documentElement.dataset.theme = theme;
    // shadcn 预设使用 .dark 类切换暗色主题，这里同步写入，避免只切换旧样式。
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  useEffect(() => {
    // 空依赖数组表示：组件第一次显示时执行一次。
    loadAll();
  }, []);

  // 用 Map 把成员 id 转成姓名，渲染表格时不用每次都遍历 members。
  const memberMap = useMemo(() => new Map(members.map((member) => [member.id, member.real_name])), [members]);
  // 项目和需求也用 Map 做 ID 到名称的转换。
  // 后端保存的是数字 ID，前端展示给用户时要显示可读名称。
  const projectMap = useMemo(() => new Map(projects.map((project) => [project.id, project.name])), [projects]);
  const requirementMap = useMemo(() => new Map(requirements.map((item) => [item.id, item.title])), [requirements]);
  const isAdmin = currentUser?.role === "super_admin" || currentUser?.role === "admin";
  const visibleNavItems = navItems.filter((item) => isAdmin || item.id !== "logs");

  function setPage(nextPage: Page) {
    // 页面切换时同步写入 localStorage。
    localStorage.setItem("pm_page", nextPage);
    setPageState(nextPage);
  }

  function setTheme(nextTheme: "light" | "dark") {
    // 主题切换时同步写入 localStorage。
    localStorage.setItem("pm_theme", nextTheme);
    setThemeState(nextTheme);
  }

  async function changeCurrentUser(userId: string) {
    // 这是本地开发用的“模拟登录切换”。
    // 真实登录做好以后，会改成登录态/JWT，不再让用户手动选 X-User-Id。
    localStorage.setItem("pm_user_id", userId);
    setSelectedUserId(userId);
    if (page === "logs") {
      setPage("dashboard");
    }
    await loadAll();
  }

  return (
    <div className="app-shell">
      {/* 左侧导航栏：点击按钮只改变 page 状态，不会刷新浏览器页面。 */}
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">PM</span>
          <div>
            <strong>项目管理系统</strong>
            <small>Simple TaskManagement</small>
          </div>
        </div>
        <nav>
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            return (
              <Button className={page === item.id ? "nav-item active" : "nav-item"} variant="ghost" key={item.id} onClick={() => setPage(item.id)}>
                <Icon size={18} />
                <span>{item.label}</span>
              </Button>
            );
          })}
        </nav>
      </aside>

      {/* 右侧主内容区：顶部工具栏 + 当前 page 对应的页面组件。 */}
      <main className="main">
        <header className="topbar">
          <div>
            <h1>{navItems.find((item) => item.id === page)?.label}</h1>
            <p>项目、需求、任务、工时的基础闭环已经接入后端 API。</p>
          </div>
          <div className="toolbar">
            <label className="user-switcher" title="本地开发模拟登录用户">
              <span>当前用户</span>
              <SelectBox
                className="user-select"
                value={selectedUserId}
                onChange={changeCurrentUser}
                options={members.map((member) => ({
                  value: String(member.id),
                  label: `${member.real_name} (${member.role})`,
                }))}
              />
            </label>
            <Button className="icon-button" size="icon" variant="outline" title="刷新数据" onClick={loadAll}>
              <RefreshCw size={18} className={loading ? "spin" : ""} />
            </Button>
            <Button className="icon-button" size="icon" variant="outline" title="切换主题" onClick={() => setTheme(theme === "light" ? "dark" : "light")}>
              {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
            </Button>
          </div>
        </header>

        {error && <div className="alert">{error}</div>}

        {/* 根据 page 的值决定显示哪个页面。 */}
        {page === "dashboard" && (
          <DashboardView
            dashboard={dashboard}
            projects={projects}
            requirements={requirements}
            tasks={tasks}
            memberMap={memberMap}
            projectMap={projectMap}
            requirementMap={requirementMap}
          />
        )}
        {/* 项目管理页面 */}
        {page === "projects" && <ProjectsView projects={projects} members={members} memberMap={memberMap} currentUser={currentUser} isAdmin={isAdmin} reload={loadAll} />}
        {/* 需求管理页面 */}
        {page === "requirements" && <RequirementsView requirements={requirements} projects={projects} members={members} memberMap={memberMap} projectMap={projectMap} currentUser={currentUser} isAdmin={isAdmin} reload={loadAll} />}
        {/* 任务管理页面 */}
        {page === "tasks" && <TasksView tasks={tasks} requirements={requirements} members={members} memberMap={memberMap} requirementMap={requirementMap} currentUser={currentUser} isAdmin={isAdmin} reload={loadAll} />}
        {/* 成员管理页面 */}
        {page === "members" && <MembersView members={members} reload={loadAll} />}
        {/* 操作日志页面 */}
        {page === "logs" && isAdmin && <LogsView reloadAll={loadAll} />}
        {/* 统计报表页面 */}
        {page === "reports" && <ReportsView />}
      </main>
    </div>
  );
}

// 工作台页面
// 作用：
// 1. 展示系统整体统计：项目数、需求数、任务数、延期数、实际工时。
// 2. 展示最近需求、项目概览和待处理任务。
// 3. 这是用户进入系统后最先看到的总览页。
//
// 数据来源：
// - dashboard 来自 /api/v1/reports/dashboard
// - projects 来自 /api/v1/projects
// - requirements 来自 /api/v1/requirements
// - tasks 来自 /api/v1/tasks
function DashboardView({
  dashboard,
  projects,
  requirements,
  tasks,
  memberMap,
  projectMap,
  requirementMap,
}: {
  dashboard: Dashboard | null;
  projects: Project[];
  requirements: Requirement[];
  tasks: Task[];
  memberMap: Map<number, string>;
  projectMap: Map<number, string>;
  requirementMap: Map<number, string>;
}) {
  // 工作台指标来自 /api/v1/reports/dashboard。
  const stats = [
    ["项目数", dashboard?.project_count ?? 0],
    ["需求数", dashboard?.requirement_count ?? 0],
    ["任务数", dashboard?.task_count ?? 0],
    ["延期数", dashboard?.overdue_count ?? 0],
    ["实际工时", dashboard?.actual_hours ?? "0"],
  ];
  return (
    <>
      {/* 顶部指标卡片区：把后端汇总好的数字直接展示出来。 */}
      <section className="metric-grid">
        {stats.map(([label, value]) => (
          <Card className="metric" size="sm" key={label}>
            <CardContent>
              <span>{label}</span>
              <strong>{value}</strong>
            </CardContent>
          </Card>
        ))}
      </section>

      {/* 中间两列表格：左边是近期需求，右边是项目概览。 */}
      <section className="content-grid">
        <Table title="近期需求" headers={["编号", "标题", "项目", "负责人", "状态", "风险"]}>
          {requirements.slice(0, 6).map((item) => (
            // 如果需求延期，用红色背景；如果只是有风险，用黄色背景。
            <tr key={item.id} className={item.is_overdue ? "danger-row" : item.risk_reasons.length ? "risk-row" : ""}>
              <td>{item.display_no}</td>
              <td>{item.title}</td>
              <td>{projectMap.get(item.project_id) ?? item.project_id}</td>
              <td>{memberMap.get(item.owner_id) ?? item.owner_id}</td>
              <td><StatusPill value={item.life_cycle_status} /></td>
              <td>{item.risk_reasons.join(", ") || "-"}</td>
            </tr>
          ))}
        </Table>
        <Table title="项目概览" headers={["编号", "项目", "状态"]}>
          {projects.slice(0, 6).map((item) => (
            <tr key={item.id}>
              <td>{item.display_no}</td>
              <td>{item.name}</td>
              <td><StatusPill value={item.status} /></td>
            </tr>
          ))}
        </Table>
      </section>

      {/* 底部任务表：展示最近的任务处理情况。 */}
      <Table title="待处理任务" headers={["编号", "任务", "需求", "负责人", "进度", "工时"]}>
        {tasks.slice(0, 8).map((item) => (
          <tr key={item.id} className={item.is_overdue ? "danger-row" : ""}>
            <td>{item.display_no}</td>
            <td>{item.title}</td>
            <td>{requirementMap.get(item.requirement_id) ?? item.requirement_id}</td>
            <td>{memberMap.get(item.owner_id) ?? item.owner_id}</td>
            <td>{item.progress}%</td>
            <td>{item.actual_hours}/{item.estimated_hours}</td>
          </tr>
        ))}
      </Table>
    </>
  );
}

// 项目管理页面
// 作用：
// 1. 查看项目列表。
// 2. 快速新增项目。
// 3. 推进项目状态、软删除项目、恢复已删除项目。
//
// 注意：
// - 删除不是物理删除，后端只会填 deleted_at，所以页面可以恢复。
// - 修改项目状态时必须把 version 一起传给后端，用来做乐观锁校验。
function ProjectsView({
  projects,
  members,
  memberMap,
  currentUser,
  isAdmin,
  reload,
}: {
  projects: Project[];
  members: Member[];
  memberMap: Map<number, string>;
  currentUser: Member | null;
  isAdmin: boolean;
  reload: () => Promise<void>;
}) {
  const [fields, setFields] = useState<FieldDefinition[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<number | null>(null);
  const [newFieldDraft, setNewFieldDraft] = useState<FieldDraft | null>(null);
  const [editingFieldDraft, setEditingFieldDraft] = useState<FieldEditDraft | null>(null);
  const [showFieldConfig, setShowFieldConfig] = useState(false);
  const [openHeaderFieldMenuId, setOpenHeaderFieldMenuId] = useState<number | null>(null);
  const [draggingFieldId, setDraggingFieldId] = useState<number | null>(null);
  const [draggingColumnId, setDraggingColumnId] = useState<string | null>(null);
  const [openProjectColumnMenuId, setOpenProjectColumnMenuId] = useState<string | null>(null);
  const [projectColumnOrder, setProjectColumnOrder] = useState<string[]>(() => readStringArrayStorage("pm_project_column_order"));
  const [projectColumnWidths, setProjectColumnWidths] = useState<Record<string, number>>(() => readNumberRecordStorage("pm_project_column_widths"));
  const [projectColumnLabels, setProjectColumnLabels] = useState<Record<string, string>>(() => readStringRecordStorage("pm_project_column_labels"));
  const [editingProjectColumnDraft, setEditingProjectColumnDraft] = useState<ProjectColumnDraft | null>(null);
  const [fieldWarning, setFieldWarning] = useState<string | null>(null);

  async function loadProjectFields() {
    // 项目字段配置来自 field_definitions，table_key 固定是 projects。
    // 管理员新增字段后，项目新增表单和项目列表会按这里的配置自动变化。
    if (!isAdmin) {
      setFields([]);
      return;
    }
    setFields(await getData<FieldDefinition[]>("/api/v1/fields/projects"));
  }

  useEffect(() => {
    loadProjectFields();
  }, [isAdmin]);

  useEffect(() => {
    // 字段配置面板需要有一个当前选中的字段。
    // 如果删除了当前字段，就自动选中列表里的第一条字段。
    if (!fields.length) {
      setSelectedFieldId(null);
      return;
    }
    if (!selectedFieldId || !fields.some((field) => field.id === selectedFieldId)) {
      setSelectedFieldId(fields[0].id);
    }
  }, [fields, selectedFieldId]);

  const visibleFields = fields.filter((field) => field.visible);
  const selectedField = fields.find((field) => field.id === selectedFieldId) ?? null;
  const projectFieldColumnIds = visibleFields.map((field) => `field:${field.id}`);

  function createEditDraft(field: FieldDefinition): FieldEditDraft {
    return {
      label: field.label,
      type: field.type,
      options: (field.options ?? []).join("\n"),
      linkedRule: field.linked_rule ?? {},
      visible: field.visible,
      required: field.required,
    };
  }

  async function changeStatus(project: Project, status: string) {
    // 更新接口必须带 version。后端会用它判断这条数据有没有被别人改过。
    await putData(`/api/v1/projects/${project.id}`, { version: project.version, status });
    await reload();
  }
  async function remove(project: Project) {
    // 调 DELETE 接口后，后端执行软删除。
    await deleteData(`/api/v1/projects/${project.id}`);
    await reload();
  }
  async function restore(project: Project) {
    // 恢复接口会清空 deleted_at，并恢复同批次删除的下级需求/任务。
    await postData(`/api/v1/projects/${project.id}/restore`, {});
    await reload();
  }
  async function createProject() {
    // 新增项目只创建一条默认记录。
    // 后续会把项目列表做成可直接编辑，创建后用户在列表里改名称和字段值。
    await postData("/api/v1/projects", {
      name: "新项目",
      // 普通用户只能给自己创建项目；管理员默认选第一个成员作为负责人。
      owner_id: isAdmin ? members[0]?.id ?? currentUser?.id ?? 1 : currentUser?.id ?? 1,
      status: "pending",
      custom_field_value: {},
    });
    await reload();
  }

  function openNewFieldCard() {
    // 模仿多维表格：点击“新增字段”只打开编辑卡片，不马上创建数据库记录。
    // 用户点“确定”以后，才真正调用后端新增字段接口。
    setShowFieldConfig(true);
    setNewFieldDraft({ label: "新字段", type: "text", options: "", linkedRule: {} });
    setEditingFieldDraft(null);
    setSelectedFieldId(null);
    setFieldWarning(null);
  }

  function closeFieldConfig() {
    // 关闭浮层时保留已保存字段，只丢弃尚未确认的新字段草稿。
    setShowFieldConfig(false);
    setNewFieldDraft(null);
    setEditingFieldDraft(null);
    setOpenHeaderFieldMenuId(null);
    setFieldWarning(null);
  }

  async function createField() {
    // 新增字段配置，不会给 projects 表新增真实列。
    // 真实值会保存到 projects.custom_field_value 这个 JSON 字段里。
    if (!newFieldDraft || !newFieldDraft.label.trim()) {
      setFieldWarning("字段标题不能为空。");
      return;
    }
    const createdAt = Date.now();
    setFieldWarning(null);
    const created = await postData<FieldDefinition>("/api/v1/fields", {
      table_key: "projects",
      field_key: `project_field_${createdAt}`,
      label: newFieldDraft.label.trim(),
      type: newFieldDraft.type,
      required: false,
      visible: true,
      editable: true,
      sort_order: fields.length * 10 + 10,
      options: null,
      linked_rule: {},
    });
    setSelectedFieldId(created.id);
    setNewFieldDraft(null);
    setShowFieldConfig(false);
    await loadProjectFields();
  }

  async function updateField(field: FieldDefinition, patch: Partial<Pick<FieldDefinition, "label" | "type" | "options" | "visible" | "required" | "sort_order" | "linked_rule">>) {
    // 修改字段类型时，后端会检查已有项目数据。
    // 如果旧值不能转换成新类型，会替换为默认值并通过 warning 告诉前端。
    setFieldWarning(null);
    const result = await putData<FieldUpdateResult>(`/api/v1/fields/${field.id}`, { version: field.version, ...patch });
    if (result.warning) {
      setFieldWarning(result.warning);
    }
    await loadProjectFields();
    await reload();
    return result;
  }

  async function saveEditingField() {
    if (!selectedField || !editingFieldDraft) {
      return;
    }
    if (!editingFieldDraft.label.trim()) {
      setFieldWarning("字段标题不能为空。");
      return;
    }

    const result = await updateField(selectedField, {
      label: editingFieldDraft.label.trim(),
      type: editingFieldDraft.type,
    });

    if (!result.warning) {
      closeFieldConfig();
    }
  }

  async function moveField(field: FieldDefinition, direction: "up" | "down") {
    // 字段排序影响项目表格里的列顺序。
    // 这里先用“上移/下移”实现，逻辑比拖拽更稳定；后面可以在这个基础上换成拖拽。
    const currentIndex = fields.findIndex((item) => item.id === field.id);
    const targetIndex = direction === "up" ? currentIndex - 1 : currentIndex + 1;
    const targetField = fields[targetIndex];
    if (!targetField) {
      return;
    }
    setFieldWarning(null);
    await Promise.all([
      putData<FieldUpdateResult>(`/api/v1/fields/${field.id}`, { version: field.version, sort_order: targetField.sort_order }),
      putData<FieldUpdateResult>(`/api/v1/fields/${targetField.id}`, { version: targetField.version, sort_order: field.sort_order }),
    ]);
    await loadProjectFields();
    await reload();
  }

  async function reorderFieldByDrop(targetField: FieldDefinition) {
    // 拖拽排序：把正在拖动的字段插入到目标字段的位置。
    // 保存时重新生成 sort_order，后端再按 sort_order 返回字段列表。
    if (!draggingFieldId || draggingFieldId === targetField.id) {
      setDraggingFieldId(null);
      return;
    }
    const draggingField = fields.find((field) => field.id === draggingFieldId);
    if (!draggingField) {
      setDraggingFieldId(null);
      return;
    }
    const nextFields = fields.filter((field) => field.id !== draggingFieldId);
    const targetIndex = nextFields.findIndex((field) => field.id === targetField.id);
    nextFields.splice(targetIndex, 0, draggingField);
    setFieldWarning(null);
    await Promise.all(
      nextFields.map((field, index) =>
        putData<FieldUpdateResult>(`/api/v1/fields/${field.id}`, {
          version: field.version,
          sort_order: (index + 1) * 10,
        }),
      ),
    );
    setDraggingFieldId(null);
    await loadProjectFields();
    await reload();
  }

  function editFieldFromHeader(field: FieldDefinition) {
    // 表头三点菜单里的“修改字段/列”会打开字段编辑浮层。
    setShowFieldConfig(true);
    setNewFieldDraft(null);
    setEditingFieldDraft(createEditDraft(field));
    setSelectedFieldId(field.id);
    setOpenHeaderFieldMenuId(null);
  }

  function insertFieldFromHeader() {
    // 表头菜单里的“插入字段/列”复用新增字段卡片。
    // 目前新增后默认排在最后；后续可根据点击的是左插入还是右插入计算 sort_order。
    setOpenHeaderFieldMenuId(null);
    openNewFieldCard();
  }

  function projectColumnLabel(columnId: string, fallback: string): string {
    return projectColumnLabels[columnId] || fallback;
  }

  function openProjectColumnConfig(columnId: string, label: string) {
    setEditingProjectColumnDraft({ id: columnId, label, type: systemProjectColumnType(columnId) });
  }

  function saveProjectColumnConfig() {
    if (!editingProjectColumnDraft?.label.trim()) {
      return;
    }
    const nextLabels = { ...projectColumnLabels, [editingProjectColumnDraft.id]: editingProjectColumnDraft.label.trim() };
    setProjectColumnLabels(nextLabels);
    localStorage.setItem("pm_project_column_labels", JSON.stringify(nextLabels));
    setEditingProjectColumnDraft(null);
  }

  function moveProjectColumn(columnId: string, direction: "left" | "right") {
    const currentIds = mergeProjectColumnOrder(projectColumnOrder, [
      "display_no",
      "name",
      "owner",
      ...projectFieldColumnIds,
      "status",
      "actions",
    ]);
    const currentIndex = currentIds.indexOf(columnId);
    const targetIndex = direction === "left" ? currentIndex - 1 : currentIndex + 1;
    if (currentIndex < 0 || targetIndex < 0 || targetIndex >= currentIds.length) {
      return;
    }
    const nextIds = [...currentIds];
    const [movedColumn] = nextIds.splice(currentIndex, 1);
    nextIds.splice(targetIndex, 0, movedColumn);
    setProjectColumnOrder(nextIds);
    localStorage.setItem("pm_project_column_order", JSON.stringify(nextIds));
  }

  function reorderProjectColumn(targetColumnId: string) {
    // 表头拖拽只改变当前页面的列显示顺序，保存到 localStorage，刷新后仍保持。
    if (!draggingColumnId || draggingColumnId === targetColumnId) {
      setDraggingColumnId(null);
      return;
    }
    const currentIds = mergeProjectColumnOrder(projectColumnOrder, [
      "display_no",
      "name",
      "owner",
      ...projectFieldColumnIds,
      "status",
      "actions",
    ]);
    const nextIds = currentIds.filter((id) => id !== draggingColumnId);
    const targetIndex = nextIds.indexOf(targetColumnId);
    nextIds.splice(targetIndex, 0, draggingColumnId);
    setProjectColumnOrder(nextIds);
    localStorage.setItem("pm_project_column_order", JSON.stringify(nextIds));
    setDraggingColumnId(null);
  }

  function resizeProjectColumn(columnId: string, startX: number, startWidth: number) {
    // 拖动表头右侧细线调整列宽。宽度存在 localStorage，避免刷新后丢失。
    function handleMouseMove(event: globalThis.MouseEvent) {
      const nextWidth = Math.max(72, Math.round(startWidth + event.clientX - startX));
      setProjectColumnWidths((prev) => {
        const next = { ...prev, [columnId]: nextWidth };
        localStorage.setItem("pm_project_column_widths", JSON.stringify(next));
        return next;
      });
    }
    function handleMouseUp() {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
      document.body.classList.remove("is-resizing-column");
    }
    document.body.classList.add("is-resizing-column");
    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);
  }

  function systemProjectColumnType(columnId: string): FieldType {
    // 这些是系统固定列，不来自 field_definitions 表；这里给编辑弹窗展示一个只读字段类型。
    if (columnId === "display_no") {
      return "number";
    }
    if (columnId === "owner" || columnId === "status") {
      return "select";
    }
    if (columnId === "delivery_date") {
      return "date";
    }
    return "text";
  }

  async function updateProject(project: Project, patch: Partial<Pick<Project, "name" | "owner_id" | "status" | "custom_field_value">>) {
    // 项目列表里的单元格编辑统一走这个函数。
    // 每次提交都带上 version，后端可以防止多人同时编辑时互相覆盖。
    await putData(`/api/v1/projects/${project.id}`, { version: project.version, ...patch });
    await reload();
  }

  async function updateProjectCustomValue(project: Project, field: FieldDefinition, value: unknown) {
    // 自定义字段的值都合并进 custom_field_value 这个 JSON 对象。
    // 只改当前字段，不影响同一个项目的其它自定义字段。
    const nextCustomValue = {
      ...(project.custom_field_value ?? {}),
      [field.field_key]: normalizeCustomInput(field, value),
    };
    await updateProject(project, { custom_field_value: nextCustomValue });
  }

  async function deleteField(field: FieldDefinition) {
    // 删除字段配置只会软删除字段定义，不会删除项目历史 JSON 数据。
    // 这样误删字段后，后续还可以从数据库审计记录里追溯。
    if (!window.confirm(`确认删除字段「${field.label}」吗？历史项目数据不会显示，但不会被物理删除。`)) {
      return;
    }
    setFieldWarning(null);
    await deleteData(`/api/v1/fields/${field.id}`);
    await loadProjectFields();
    await reload();
  }

  const projectColumns = mergeProjectColumns([
    {
      id: "display_no",
      header: (
        <ProjectColumnHeaderMenu
          label={projectColumnLabel("display_no", "编号")}
          menuOpen={openProjectColumnMenuId === "display_no"}
          onToggleMenu={() => setOpenProjectColumnMenuId(openProjectColumnMenuId === "display_no" ? null : "display_no")}
          onEdit={() => openProjectColumnConfig("display_no", projectColumnLabel("display_no", "编号"))}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveProjectColumn("display_no", "left")}
          onMoveRight={() => moveProjectColumn("display_no", "right")}
        />
      ),
      defaultWidth: 96,
      cell: (project) => project.display_no,
    },
    {
      id: "name",
      header: (
        <ProjectColumnHeaderMenu
          label={projectColumnLabel("name", "名称")}
          menuOpen={openProjectColumnMenuId === "name"}
          onToggleMenu={() => setOpenProjectColumnMenuId(openProjectColumnMenuId === "name" ? null : "name")}
          onEdit={() => openProjectColumnConfig("name", projectColumnLabel("name", "名称"))}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveProjectColumn("name", "left")}
          onMoveRight={() => moveProjectColumn("name", "right")}
        />
      ),
      defaultWidth: 220,
      cell: (project) => (
        <Input
          className="cell-input"
          defaultValue={project.name}
          disabled={Boolean(project.deleted_at)}
          onBlur={(event) => {
            if (event.target.value.trim() && event.target.value !== project.name) {
              updateProject(project, { name: event.target.value.trim() });
            }
          }}
        />
      ),
    },
    {
      id: "owner",
      header: (
        <ProjectColumnHeaderMenu
          label={projectColumnLabel("owner", "负责人")}
          menuOpen={openProjectColumnMenuId === "owner"}
          onToggleMenu={() => setOpenProjectColumnMenuId(openProjectColumnMenuId === "owner" ? null : "owner")}
          onEdit={() => openProjectColumnConfig("owner", projectColumnLabel("owner", "负责人"))}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveProjectColumn("owner", "left")}
          onMoveRight={() => moveProjectColumn("owner", "right")}
        />
      ),
      defaultWidth: 190,
      cell: (project) => (
        <SelectBox
          className="cell-input"
          value={String(project.owner_id)}
          disabled={Boolean(project.deleted_at) || !isAdmin}
          onChange={(value) => updateProject(project, { owner_id: Number(value) })}
          options={members.map((member) => ({
            value: String(member.id),
            label: memberMap.get(member.id) ?? member.real_name,
          }))}
        />
      ),
    },
    ...visibleFields.map((field): ProjectTableColumn => ({
      id: `field:${field.id}`,
      header: (
        <ProjectColumnHeaderMenu
          label={field.label}
          menuOpen={openHeaderFieldMenuId === field.id}
          onToggleMenu={() => setOpenHeaderFieldMenuId(openHeaderFieldMenuId === field.id ? null : field.id)}
          onEdit={() => editFieldFromHeader(field)}
          onHide={() => updateField(field, { visible: false })}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveField(field, "up")}
          onMoveRight={() => moveField(field, "down")}
          onDelete={() => deleteField(field)}
        />
      ),
      defaultWidth: 180,
      cell: (project) => (
        <ProjectCustomFieldInput
          field={field}
          members={members}
          disabled={Boolean(project.deleted_at)}
          value={project.custom_field_value?.[field.field_key]}
          onSave={(value) => updateProjectCustomValue(project, field, value)}
        />
      ),
    })),
    {
      id: "status",
      header: (
        <ProjectColumnHeaderMenu
          label={projectColumnLabel("status", "状态")}
          menuOpen={openProjectColumnMenuId === "status"}
          onToggleMenu={() => setOpenProjectColumnMenuId(openProjectColumnMenuId === "status" ? null : "status")}
          onEdit={() => openProjectColumnConfig("status", projectColumnLabel("status", "状态"))}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveProjectColumn("status", "left")}
          onMoveRight={() => moveProjectColumn("status", "right")}
        />
      ),
      defaultWidth: 160,
      cell: (project) => (
        <SelectBox
          className="cell-input"
          value={project.status}
          disabled={Boolean(project.deleted_at)}
          onChange={(value) => updateProject(project, { status: value })}
          options={projectStatusOptions}
        />
      ),
    },
    {
      id: "actions",
      header: (
        <ProjectColumnHeaderMenu
          label={projectColumnLabel("actions", "操作")}
          menuOpen={openProjectColumnMenuId === "actions"}
          onToggleMenu={() => setOpenProjectColumnMenuId(openProjectColumnMenuId === "actions" ? null : "actions")}
          onEdit={() => openProjectColumnConfig("actions", projectColumnLabel("actions", "操作"))}
          onInsertLeft={insertFieldFromHeader}
          onInsertRight={insertFieldFromHeader}
          onMoveLeft={() => moveProjectColumn("actions", "left")}
          onMoveRight={() => moveProjectColumn("actions", "right")}
        />
      ),
      defaultWidth: 64,
      cell: (project) => (
        <RowActions>
          <ProjectActionsMenu
            project={project}
            isAdmin={isAdmin}
            onStart={() => changeStatus(project, "active")}
            onComplete={() => changeStatus(project, "completed")}
            onDelete={() => remove(project)}
            onRestore={() => restore(project)}
          />
        </RowActions>
      ),
    },
  ], projectColumnOrder);

  return (
    <>
      <div className="project-toolbar-area">
        <div className="section-toolbar">
          <Button type="button" onClick={createProject}>新增项目</Button>
          {isAdmin && <Button type="button" variant="outline" onClick={openNewFieldCard}>新增字段</Button>}
        </div>

        <Dialog open={isAdmin && showFieldConfig} onOpenChange={(open) => {
          if (!open) {
            closeFieldConfig();
          }
        }}>
          <DialogContent className="field-config-dialog sm:max-w-2xl">
            <DialogHeader>
              <DialogTitle>{newFieldDraft ? "新增字段/列" : "修改字段/列"}</DialogTitle>
            </DialogHeader>
            {fieldWarning && <div className="alert">{fieldWarning}</div>}

            {newFieldDraft ? (
              <div className="field-editor">
                <label>
                  标题
                  <Input value={newFieldDraft.label} onChange={(event) => setNewFieldDraft({ ...newFieldDraft, label: event.target.value })} placeholder="请输入字段标题" />
                </label>
                <label>
                  字段类型
                  <SelectBox
                    value={newFieldDraft.type}
                    onChange={(value) => setNewFieldDraft({ ...newFieldDraft, type: value as FieldType })}
                    options={fieldTypeOptions}
                  />
                </label>
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={closeFieldConfig}>取消</Button>
                  <Button type="button" onClick={createField}>保存</Button>
                </DialogFooter>
              </div>
            ) : selectedField && editingFieldDraft ? (
              <div className="field-editor" key={selectedField.id}>
                <label>
                  标题
                  <Input value={editingFieldDraft.label} onChange={(event) => setEditingFieldDraft({ ...editingFieldDraft, label: event.target.value })} />
                </label>
                <label>
                  字段类型
                  <SelectBox
                    value={editingFieldDraft.type}
                    onChange={(value) => setEditingFieldDraft({ ...editingFieldDraft, type: value as FieldType })}
                    options={fieldTypeOptions}
                  />
                </label>
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={closeFieldConfig}>取消</Button>
                  <Button type="button" variant="destructive" onClick={() => deleteField(selectedField)}>删除字段</Button>
                  <Button type="button" onClick={saveEditingField}>保存</Button>
                </DialogFooter>
              </div>
            ) : (
              <div className="empty-field-editor">请选择表头里的字段菜单进行修改。</div>
            )}
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(editingProjectColumnDraft)} onOpenChange={(open) => {
          if (!open) {
            setEditingProjectColumnDraft(null);
          }
        }}>
          <DialogContent className="field-config-dialog sm:max-w-md">
            <DialogHeader>
              <DialogTitle>修改字段/列</DialogTitle>
            </DialogHeader>
            {editingProjectColumnDraft && (
              <div className="field-editor">
                <label>
                  标题
                  <Input
                    value={editingProjectColumnDraft.label}
                    onChange={(event) => setEditingProjectColumnDraft({ ...editingProjectColumnDraft, label: event.target.value })}
                  />
                </label>
                <label>
                  字段类型
                  <SelectBox
                    value={editingProjectColumnDraft.type}
                    onChange={() => undefined}
                    options={fieldTypeOptions}
                    disabled
                  />
                </label>
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setEditingProjectColumnDraft(null)}>取消</Button>
                  <Button type="button" onClick={saveProjectColumnConfig}>保存</Button>
                </DialogFooter>
              </div>
            )}
          </DialogContent>
        </Dialog>
      </div>

      <ProjectTable
        columns={projectColumns}
        columnWidths={projectColumnWidths}
        draggingColumnId={draggingColumnId}
        projects={projects}
        onColumnDragStart={setDraggingColumnId}
        onColumnDragEnd={() => setDraggingColumnId(null)}
        onColumnDrop={reorderProjectColumn}
        onColumnResizeStart={resizeProjectColumn}
      />
    </>
  );
}

// 需求管理页面
// 作用：
// 1. 查看需求列表。
// 2. 快速新增需求。
// 3. 推进需求生命周期状态。
// 4. 删除和恢复需求。
//
// 生命周期顺序：
// unassigned -> scheduled -> in_progress -> submitted -> completed
// 前端只负责给出“推进”按钮，真正能不能推进由后端状态机决定。
function RequirementsView({
  requirements,
  projects,
  members,
  memberMap,
  projectMap,
  currentUser,
  isAdmin,
  reload,
}: {
  requirements: Requirement[];
  projects: Project[];
  members: Member[];
  memberMap: Map<number, string>;
  projectMap: Map<number, string>;
  currentUser: Member | null;
  isAdmin: boolean;
  reload: () => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  async function changeStatus(item: Requirement, target_status: string) {
    // 需求状态流转走专用接口，后端会检查状态机是否合法。
    await postData(`/api/v1/requirements/${item.id}/change-status`, { version: item.version, target_status });
    await reload();
  }
  async function remove(item: Requirement) {
    // 删除需求时，后端会一起软删除同批次下的任务。
    await deleteData(`/api/v1/requirements/${item.id}`);
    await reload();
  }
  async function restore(item: Requirement) {
    // 恢复需求时，后端只恢复同一删除批次的任务，避免误恢复历史删除数据。
    await postData(`/api/v1/requirements/${item.id}/restore`, {});
    await reload();
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    // MVP 为了让你快速体验，默认把新需求放到第一个项目下。
    // 后续可以改成下拉框选择项目和负责人。
    await postData("/api/v1/requirements", {
      project_id: projects[0]?.id,
      title,
      // 普通用户只能给自己创建相关需求；管理员默认选第一个成员。
      owner_id: isAdmin ? members[0]?.id ?? currentUser?.id ?? 1 : currentUser?.id ?? 1,
      requester_id: currentUser?.id ?? 1,
      priority: "normal",
      estimated_hours: 0,
      actual_hours: 0,
      custom_field_value: {},
    });
    setTitle("");
    await reload();
  }
  return (
    <>
      {/* 快速新增需求。MVP 默认挂到第一个项目下。 */}
      <InlineCreateForm placeholder="新需求标题" value={title} onChange={setTitle} onSubmit={submit} disabled={!projects.length} />
      <Table title="需求列表" headers={["编号", "标题", "项目", "负责人", "状态", "进度", "风险", "操作"]}>
        {requirements.map((item) => (
          // 优先显示删除态；未删除时再根据延期/风险决定行背景。
          <tr key={item.id} className={item.deleted_at ? "muted-row" : item.is_overdue ? "danger-row" : item.risk_reasons.length ? "risk-row" : ""}>
            <td>{item.display_no}</td>
            <td>{item.title}</td>
            <td>{projectMap.get(item.project_id) ?? item.project_id}</td>
            <td>{memberMap.get(item.owner_id) ?? item.owner_id}</td>
            <td><StatusPill value={item.life_cycle_status} /></td>
            <td>{item.progress}%</td>
            <td>{item.risk_reasons.join(", ") || "-"}</td>
            <td>
              <RowActions>
                {item.deleted_at ? (
                  isAdmin ? <Button size="sm" variant="ghost" onClick={() => restore(item)}>恢复</Button> : <span className="muted-text">无权限</span>
                ) : (
                  <>
                    {/* nextRequirementStatus 会根据当前状态算出下一步建议状态。 */}
                    <Button size="sm" variant="ghost" onClick={() => changeStatus(item, nextRequirementStatus(item.life_cycle_status))}>推进</Button>
                    {isAdmin && <Button size="sm" variant="destructive" onClick={() => remove(item)}>删除</Button>}
                  </>
                )}
              </RowActions>
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

// 任务管理页面
// 作用：
// 1. 查看任务列表。
// 2. 快速新增任务。
// 3. 推进任务状态：todo -> in_progress -> done。
// 4. 删除和恢复任务。
//
// 和需求的关系：
// - 任务必须属于某个需求。
// - 新建任务后，后端会把上层需求标记为“已拆分任务”，并汇总任务工时。
function TasksView({
  tasks,
  requirements,
  members,
  memberMap,
  requirementMap,
  currentUser,
  isAdmin,
  reload,
}: {
  tasks: Task[];
  requirements: Requirement[];
  members: Member[];
  memberMap: Map<number, string>;
  requirementMap: Map<number, string>;
  currentUser: Member | null;
  isAdmin: boolean;
  reload: () => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  async function changeStatus(task: Task, target_status: string) {
    // 任务状态流转也带 version，避免覆盖别人刚刚改过的任务。
    await postData(`/api/v1/tasks/${task.id}/change-status`, { version: task.version, target_status });
    await reload();
  }
  async function remove(task: Task) {
    // 删除任务后，后端会重新汇总对应需求的实际工时。
    await deleteData(`/api/v1/tasks/${task.id}`);
    await reload();
  }
  async function restore(task: Task) {
    // 恢复任务后，后端也会重新汇总需求工时。
    await postData(`/api/v1/tasks/${task.id}/restore`, {});
    await reload();
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    // MVP 默认把新任务挂到第一个需求下，后续会做成选择框。
    await postData("/api/v1/tasks", {
      requirement_id: requirements[0]?.id,
      title,
      // 普通用户只能给自己创建任务；管理员默认选第一个成员。
      owner_id: isAdmin ? members[0]?.id ?? currentUser?.id ?? 1 : currentUser?.id ?? 1,
      priority: "normal",
      estimated_hours: 0,
      actual_hours: 0,
      custom_field_value: {},
      collaborator_ids: [],
    });
    setTitle("");
    await reload();
  }
  return (
    <>
      {/* 快速新增任务。MVP 默认挂到第一个需求下。 */}
      <InlineCreateForm placeholder="新任务标题" value={title} onChange={setTitle} onSubmit={submit} disabled={!requirements.length} />
      <Table title="任务列表" headers={["编号", "任务", "需求", "负责人", "状态", "进度", "工时", "操作"]}>
        {tasks.map((task) => (
          // 已删除任务半透明显示；延期任务用红色背景提示。
          <tr key={task.id} className={task.deleted_at ? "muted-row" : task.is_overdue ? "danger-row" : ""}>
            <td>{task.display_no}</td>
            <td>{task.title}</td>
            <td>{requirementMap.get(task.requirement_id) ?? task.requirement_id}</td>
            <td>{memberMap.get(task.owner_id) ?? task.owner_id}</td>
            <td><StatusPill value={task.status} /></td>
            <td>{task.progress}%</td>
            <td>{task.actual_hours}/{task.estimated_hours}</td>
            <td>
              <RowActions>
                {task.deleted_at ? (
                  isAdmin ? <Button size="sm" variant="ghost" onClick={() => restore(task)}>恢复</Button> : <span className="muted-text">无权限</span>
                ) : (
                  <>
                    {/* 根据当前任务状态计算下一步，例如 todo 的下一步是 in_progress。 */}
                    <Button size="sm" variant="ghost" onClick={() => changeStatus(task, nextTaskStatus(task.status))}>推进</Button>
                    {isAdmin && <Button size="sm" variant="destructive" onClick={() => remove(task)}>删除</Button>}
                  </>
                )}
              </RowActions>
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

// 成员管理页面
// 作用：
// 1. 查看系统成员。
// 2. 快速新增普通成员。
//
// 当前 MVP 简化点：
// - 这里只做快速新增，没有做编辑角色、禁用账号、重置密码弹窗。
// - 新增成员时自动生成 username，默认密码 password123。
function MembersView({ members, reload }: { members: Member[]; reload: () => Promise<void> }) {
  const [name, setName] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    // 为了减少输入项，MVP 自动生成 username，默认密码 password123。
    await postData("/api/v1/members", {
      username: `user_${Date.now()}`,
      password: "password123",
      real_name: name,
      role: "user",
      status: "enabled",
    });
    setName("");
    await reload();
  }
  return (
    <>
      {/* 快速新增成员，只输入姓名。 */}
      <InlineCreateForm placeholder="成员姓名" value={name} onChange={setName} onSubmit={submit} />
      <Table title="成员列表" headers={["账号", "姓名", "角色", "状态"]}>
        {members.map((member) => (
          <tr key={member.id}>
            <td>{member.username}</td>
            <td>{member.real_name}</td>
            <td>{member.role}</td>
            <td><StatusPill value={member.status} /></td>
          </tr>
        ))}
      </Table>
    </>
  );
}

// 操作日志页面
// 作用：
// 1. 调用 /api/v1/logs/operations。
// 2. 展示后端记录的新增、修改、删除、导入等操作。
// 3. 提供“撤销”按钮，撤销真正逻辑由后端根据日志快照完成。
function LogsView({ reloadAll }: { reloadAll: () => Promise<void> }) {
  const [logs, setLogs] = useState<OperationLog[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function loadLogs() {
    try {
      setError(null);
      setLogs(await getData<OperationLog[]>("/api/v1/logs/operations"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "日志加载失败。");
    }
  }

  useEffect(() => {
    loadLogs();
  }, []);

  async function undo(log: OperationLog) {
    // 前端只传日志 ID，不能自己改数据。
    // 后端会根据 before_data / after_data 快照判断能否撤销。
    if (!window.confirm(`确认撤销这次 ${log.operate_type} 操作吗？`)) {
      return;
    }
    try {
      setError(null);
      await postData(`/api/v1/logs/operations/${log.id}/undo`, {});
      await loadLogs();
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "撤销失败。");
    }
  }

  return (
    <>
      {error && <div className="alert">{error}</div>}
      <div className="section-toolbar">
        <Button onClick={loadLogs}>刷新日志</Button>
      </div>
      <Table title="操作日志" headers={["时间", "表名", "记录 ID", "操作", "操作人", "删除批次", "撤销"]}>
        {logs.slice(0, 80).map((log) => (
          <tr key={log.id}>
            <td>{log.created_at}</td>
            <td>{log.table_name}</td>
            <td>{log.record_id}</td>
            <td><StatusPill value={log.operate_type} /></td>
            <td>{log.operate_user_id ?? "-"}</td>
            <td>{log.delete_batch_id ?? "-"}</td>
            <td>
              {log.operate_type === "undo" ? (
                <span className="muted-text">已撤销记录</span>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => undo(log)}>撤销</Button>
              )}
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

// 统计报表页面
// 作用：
// 1. 作为报表功能入口。
// 2. 后端已经有成员报表和项目报表 API。
// 3. 下一步可以在这里接折线图、柱状图、筛选条件和导出按钮。
function ReportsView() {
  const [memberRows, setMemberRows] = useState<MemberReport[]>([]);
  const [projectRows, setProjectRows] = useState<ProjectReport[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function loadReports() {
    try {
      setError(null);
      const [members, projects] = await Promise.all([
        getData<MemberReport[]>("/api/v1/reports/member"),
        getData<ProjectReport[]>("/api/v1/reports/project"),
      ]);
      setMemberRows(members);
      setProjectRows(projects);
    } catch (err) {
      setError(err instanceof Error ? err.message : "报表加载失败。");
    }
  }

  useEffect(() => {
    loadReports();
  }, []);

  return (
    <>
      {error && <div className="alert">{error}</div>}
      <div className="section-toolbar">
        <Button onClick={loadReports}>刷新报表</Button>
      </div>
      <section className="content-grid">
        <Table title="成员工时报表" headers={["成员", "任务数", "实际工时"]}>
          {memberRows.map((row) => (
            <tr key={row.member_id}>
              <td>{row.real_name}</td>
              <td>{row.task_count}</td>
              <td>{row.actual_hours}</td>
            </tr>
          ))}
        </Table>
        <Table title="项目工时报表" headers={["项目", "任务数", "实际工时"]}>
          {projectRows.map((row) => (
            <tr key={row.project_id}>
              <td>{row.name}</td>
              <td>{row.task_count}</td>
              <td>{row.actual_hours}</td>
            </tr>
          ))}
        </Table>
      </section>
    </>
  );
}

function InlineCreateForm({
  placeholder,
  value,
  onChange,
  onSubmit,
  disabled,
}: {
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
  disabled?: boolean;
}) {
  // 这是一个复用的小表单组件。
  // 项目、需求、任务、成员页面都用它做“快速新增”。
  return (
    <form className="inline-form" onSubmit={onSubmit}>
      <Input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} disabled={disabled} />
      <Button type="submit" disabled={disabled || !value.trim()}>新增</Button>
    </form>
  );
}

function SelectBox({
  value,
  options,
  onChange,
  disabled,
  className,
  placeholder = "请选择",
}: {
  value: string;
  options: SelectBoxOption[];
  onChange: (value: string) => void;
  disabled?: boolean;
  className?: string;
  placeholder?: string;
}) {
  // shadcn Select 是单选下拉。项目里所有普通下拉都走这里，避免每个页面自己写一套样式。
  return (
    <Select value={value} onValueChange={onChange} disabled={disabled}>
      <SelectTrigger className={className ?? "w-full"}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent position="popper" side="bottom" align="start" sideOffset={4}>
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function MultiSelectBox({
  values,
  options,
  onChange,
  disabled,
  className,
}: {
  values: string[];
  options: string[];
  onChange: (values: string[]) => void;
  disabled?: boolean;
  className?: string;
}) {
  // shadcn Select 只做单选；多选字段用 DropdownMenu + Checkbox 组合成类似多维表格的多选菜单。
  function toggleValue(option: string) {
    if (values.includes(option)) {
      onChange(values.filter((item) => item !== option));
      return;
    }
    onChange([...values, option]);
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" variant="outline" className={className ?? "w-full justify-start"} disabled={disabled}>
          {values.length ? values.join(", ") : "未选择"}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent side="bottom" align="start" sideOffset={4} className="min-w-44">
        {options.map((option) => (
          <DropdownMenuItem key={option} onSelect={(event) => {
            event.preventDefault();
            toggleValue(option);
          }}>
            <Checkbox checked={values.includes(option)} className="mr-2" />
            {option}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function Table({ title, headers, children, className }: { title: string; headers: ReactNode[]; children: ReactNode; className?: string }) {
  // 通用表格组件：外层只负责标题，表格结构和边框样式交给 shadcn Table。
  return (
    <section className={`table-section ${className ?? ""}`}>
      <h2 className="table-title">{title}</h2>
      <div className="overflow-hidden rounded-md border bg-background">
        <ShadTable className="min-w-[900px]">
          <TableHeader>
            <TableRow>{headers.map((header, index) => <TableHead key={index}>{header}</TableHead>)}</TableRow>
          </TableHeader>
          <TableBody>{renderTableRows(children)}</TableBody>
        </ShadTable>
      </div>
    </section>
  );
}

function renderTableRows(children: ReactNode) {
  // 业务页面为了好读仍然写 tr/td，这里统一转成 shadcn 的 TableRow/TableCell。
  // 这样表格视觉和交互状态都走预设组件，不再依赖全局 table 样式。
  return Children.map(children, (row) => {
    if (!isValidElement(row) || row.type !== "tr") {
      return row;
    }
    const rowProps = row.props as { className?: string; children?: ReactNode };
    return (
      <TableRow className={rowProps.className}>
        {Children.map(rowProps.children, (cell) => {
          if (!isValidElement(cell) || cell.type !== "td") {
            return cell;
          }
          const cellProps = cell.props as { className?: string; children?: ReactNode };
          return <TableCell className={cellProps.className}>{cellProps.children}</TableCell>;
        })}
      </TableRow>
    );
  });
}

function ProjectTable({
  columns,
  columnWidths,
  draggingColumnId,
  projects,
  onColumnDragStart,
  onColumnDragEnd,
  onColumnDrop,
  onColumnResizeStart,
}: {
  columns: ProjectTableColumn[];
  columnWidths: Record<string, number>;
  draggingColumnId: string | null;
  projects: Project[];
  onColumnDragStart: (columnId: string) => void;
  onColumnDragEnd: () => void;
  onColumnDrop: (columnId: string) => void;
  onColumnResizeStart: (columnId: string, startX: number, startWidth: number) => void;
}) {
  const columnStyle = (column: ProjectTableColumn): CSSProperties => ({
    width: columnWidths[column.id] ?? column.defaultWidth,
  });
  const tableMinWidth = columns.reduce((sum, column) => sum + (columnWidths[column.id] ?? column.defaultWidth), 0);

  return (
    <section className="table-section project-table">
      <h2 className="table-title">项目列表</h2>
      <div className="overflow-x-auto rounded-md border bg-background">
        <ShadTable className="project-grid-table" style={{ width: tableMinWidth }}>
          <colgroup>
            {columns.map((column) => (
              <col key={column.id} style={columnStyle(column)} />
            ))}
          </colgroup>
          <TableHeader>
            <TableRow>
              {columns.map((column) => {
                const width = columnWidths[column.id] ?? column.defaultWidth;
                return (
                  <TableHead
                    className={draggingColumnId === column.id ? "project-column-head dragging" : "project-column-head"}
                    key={column.id}
                    onDragOver={(event) => event.preventDefault()}
                    onDrop={() => onColumnDrop(column.id)}
                  >
                    <div className="project-column-header">
                      <span
                        className="header-drag-handle"
                        draggable
                        onDragStart={() => onColumnDragStart(column.id)}
                        onDragEnd={onColumnDragEnd}
                        title="拖动调整列位置"
                      >
                        ⋮⋮
                      </span>
                      <div className="project-column-header-content">{column.header}</div>
                      <button
                        aria-label="调整列宽"
                        className="column-resize-handle"
                        type="button"
                        onMouseDown={(event) => {
                          event.preventDefault();
                          onColumnResizeStart(column.id, event.clientX, width);
                        }}
                      />
                    </div>
                  </TableHead>
                );
              })}
            </TableRow>
          </TableHeader>
          <TableBody>
            {projects.map((project) => (
              <TableRow className={project.deleted_at ? "muted-row" : ""} key={project.id}>
                {columns.map((column) => (
                  <TableCell key={column.id}>{column.cell(project)}</TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </ShadTable>
      </div>
    </section>
  );
}

function mergeProjectColumns(columns: ProjectTableColumn[], savedOrder: string[]): ProjectTableColumn[] {
  const columnMap = new Map(columns.map((column) => [column.id, column]));
  const orderedColumns = savedOrder.map((id) => columnMap.get(id)).filter((column): column is ProjectTableColumn => Boolean(column));
  const missingColumns = columns.filter((column) => !savedOrder.includes(column.id));
  return [...orderedColumns, ...missingColumns];
}

function mergeProjectColumnOrder(savedOrder: string[], currentIds: string[]): string[] {
  return [...savedOrder.filter((id) => currentIds.includes(id)), ...currentIds.filter((id) => !savedOrder.includes(id))];
}

function readStringArrayStorage(key: string): string[] {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? "[]");
    return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function readNumberRecordStorage(key: string): Record<string, number> {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? "{}");
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      return {};
    }
    return Object.fromEntries(
      Object.entries(value).filter((entry): entry is [string, number] => typeof entry[0] === "string" && typeof entry[1] === "number"),
    );
  } catch {
    return {};
  }
}

function readStringRecordStorage(key: string): Record<string, string> {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? "{}");
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      return {};
    }
    return Object.fromEntries(
      Object.entries(value).filter((entry): entry is [string, string] => typeof entry[0] === "string" && typeof entry[1] === "string"),
    );
  } catch {
    return {};
  }
}

function ProjectColumnHeaderMenu({
  label,
  menuOpen,
  onToggleMenu,
  onEdit,
  onHide,
  onInsertLeft,
  onInsertRight,
  onMoveLeft,
  onMoveRight,
  onDelete,
}: {
  label: string;
  menuOpen: boolean;
  onToggleMenu: () => void;
  onEdit: () => void;
  onHide?: () => void;
  onInsertLeft: () => void;
  onInsertRight: () => void;
  onMoveLeft: () => void;
  onMoveRight: () => void;
  onDelete?: () => void;
}) {
  // 项目列表所有列的表头菜单。
  // 自定义字段有后端字段定义；固定列只支持本地标题、位置和宽度设置，删除/隐藏先禁用。
  return (
    <div className="project-field-header">
      <span className="header-field-name">{label}</span>
      <DropdownMenu open={menuOpen} onOpenChange={onToggleMenu}>
        <DropdownMenuTrigger asChild>
          <Button className="header-menu-button" size="icon-xs" variant="ghost" type="button" title="字段菜单">
            <MoreVertical size={15} />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="min-w-44">
          <DropdownMenuItem onClick={onEdit}>修改字段/列</DropdownMenuItem>
          <DropdownMenuItem disabled={!onHide} onClick={onHide}>隐藏字段</DropdownMenuItem>
          <DropdownMenuItem onClick={onInsertLeft}>向左插入字段/列</DropdownMenuItem>
          <DropdownMenuItem onClick={onInsertRight}>向右插入字段/列</DropdownMenuItem>
          <DropdownMenuItem onClick={onMoveLeft}>左移字段/列</DropdownMenuItem>
          <DropdownMenuItem onClick={onMoveRight}>右移字段/列</DropdownMenuItem>
          <DropdownMenuItem disabled={!onDelete} variant="destructive" onClick={onDelete}>删除字段/列</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}

function FieldTypeConfigPanel({
  type,
  linkedRule,
  onChange,
}: {
  type: FieldType;
  linkedRule: Record<string, unknown>;
  onChange: (linkedRule: Record<string, unknown>) => void;
}) {
  // “修改字段/列”里的类型配置区。
  // 不同字段类型显示不同配置，配置统一保存到 field_definitions.linked_rule。
  function patchRule(patch: Record<string, unknown>) {
    onChange({ ...linkedRule, ...patch });
  }

  if (type === "select" || type === "multi_select") {
    return (
      <FieldTypeConfigCard title="选项字段配置">
        <label>
          选项显示方式
          <SelectBox
            value={stringRule(linkedRule, "optionStyle", "tag")}
            onChange={(value) => patchRule({ optionStyle: value })}
            options={[
              { value: "tag", label: "彩色标签" },
              { value: "plain", label: "普通文字" },
            ]}
          />
        </label>
        <label>
          默认选项
          <Input defaultValue={stringRule(linkedRule, "defaultValue")} onBlur={(event) => patchRule({ defaultValue: event.target.value })} placeholder="留空表示无默认值" />
        </label>
      </FieldTypeConfigCard>
    );
  }

  if (type === "number") {
    return (
      <FieldTypeConfigCard title="数字字段配置">
        <div className="field-editor-grid">
          <label>
            小数位数
            <SelectBox
              value={stringRule(linkedRule, "precision", "0")}
              onChange={(value) => patchRule({ precision: Number(value) })}
              options={[
                { value: "0", label: "整数" },
                { value: "1", label: "1 位小数" },
                { value: "2", label: "2 位小数" },
              ]}
            />
          </label>
          <label>
            最小值
            <Input type="number" defaultValue={stringRule(linkedRule, "min")} onBlur={(event) => patchRule({ min: event.target.value === "" ? null : Number(event.target.value) })} />
          </label>
          <label>
            最大值
            <Input type="number" defaultValue={stringRule(linkedRule, "max")} onBlur={(event) => patchRule({ max: event.target.value === "" ? null : Number(event.target.value) })} />
          </label>
        </div>
      </FieldTypeConfigCard>
    );
  }

  if (type === "date") {
    return (
      <FieldTypeConfigCard title="日期字段配置">
        <div className="field-editor-grid">
          <label>
            日期格式
            <SelectBox
              value={stringRule(linkedRule, "dateFormat", "YYYY-MM-DD")}
              onChange={(value) => patchRule({ dateFormat: value })}
              options={[
                { value: "YYYY-MM-DD", label: "年-月-日" },
                { value: "YYYY/MM/DD", label: "年/月/日" },
                { value: "MM/DD/YYYY", label: "月/日/年" },
              ]}
            />
          </label>
          <label>
            默认日期
            <SelectBox
              value={stringRule(linkedRule, "defaultDate", "empty")}
              onChange={(value) => patchRule({ defaultDate: value })}
              options={[
                { value: "empty", label: "留空" },
                { value: "today", label: "今天" },
              ]}
            />
          </label>
        </div>
      </FieldTypeConfigCard>
    );
  }

  if (type === "boolean") {
    return (
      <FieldTypeConfigCard title="开关字段配置">
        <div className="field-editor-grid">
          <label>
            开启文案
            <Input defaultValue={stringRule(linkedRule, "trueLabel", "是")} onBlur={(event) => patchRule({ trueLabel: event.target.value })} />
          </label>
          <label>
            关闭文案
            <Input defaultValue={stringRule(linkedRule, "falseLabel", "否")} onBlur={(event) => patchRule({ falseLabel: event.target.value })} />
          </label>
          <label>
            默认状态
            <SelectBox
              value={stringRule(linkedRule, "defaultValue", "false")}
              onChange={(value) => patchRule({ defaultValue: value === "true" })}
              options={[
                { value: "false", label: "关闭" },
                { value: "true", label: "开启" },
              ]}
            />
          </label>
        </div>
      </FieldTypeConfigCard>
    );
  }

  if (type === "member") {
    return (
      <FieldTypeConfigCard title="成员字段配置">
        <label>
          选择方式
          <SelectBox
            value={stringRule(linkedRule, "memberMode", "single")}
            onChange={(value) => patchRule({ memberMode: value })}
            options={[
              { value: "single", label: "单成员" },
              { value: "multiple", label: "多成员（预留）" },
            ]}
          />
        </label>
      </FieldTypeConfigCard>
    );
  }

  if (type === "textarea") {
    return (
      <FieldTypeConfigCard title="说明文字配置">
        <label>
          默认说明
          <Textarea defaultValue={stringRule(linkedRule, "defaultValue")} onBlur={(event) => patchRule({ defaultValue: event.target.value })} placeholder="留空表示无默认说明" />
        </label>
      </FieldTypeConfigCard>
    );
  }

  return (
    <FieldTypeConfigCard title="文本字段配置">
      <label>
        默认文本
        <Input defaultValue={stringRule(linkedRule, "defaultValue")} onBlur={(event) => patchRule({ defaultValue: event.target.value })} placeholder="留空表示无默认值" />
      </label>
    </FieldTypeConfigCard>
  );
}

function FieldTypeConfigCard({ title, children }: { title: string; children: ReactNode }) {
  // 字段类型的附加配置直接使用 shadcn Card，避免再写一套自定义面板样式。
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="field-type-config-content">{children}</CardContent>
    </Card>
  );
}

function StatusPill({ value }: { value: string }) {
  // 状态标签。className 带上具体状态，后续可按状态定制颜色。
  return <Badge variant="secondary" className={`pill pill-${value}`}>{displayValue(value)}</Badge>;
}

function ProjectActionsMenu({
  project,
  isAdmin,
  onStart,
  onComplete,
  onDelete,
  onRestore,
}: {
  project: Project;
  isAdmin: boolean;
  onStart: () => void;
  onComplete: () => void;
  onDelete: () => void;
  onRestore: () => void;
}) {
  // 项目列表列数会随自定义字段增加，所以行操作收进菜单，避免操作列长期占用横向空间。
  if (project.deleted_at && !isAdmin) {
    return <span className="muted-text">无权限</span>;
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button className="row-menu-button" size="icon-xs" variant="ghost" title="项目操作">
          <MoreVertical size={15} />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-32">
        {project.deleted_at ? (
          <DropdownMenuItem onSelect={onRestore}>
            <RotateCcw size={15} />
            恢复
          </DropdownMenuItem>
        ) : (
          <>
            <DropdownMenuItem onSelect={onStart}>
              <Play size={15} />
              开始
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={onComplete}>
              <CheckCircle2 size={15} />
              完成
            </DropdownMenuItem>
            {isAdmin && (
              <DropdownMenuItem variant="destructive" onSelect={onDelete}>
                <Trash2 size={15} />
                删除
              </DropdownMenuItem>
            )}
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function RowActions({ children }: { children: ReactNode }) {
  // 表格行右侧操作按钮容器。
  return <div className="row-actions">{children}</div>;
}

function ProjectCustomFieldInput({
  field,
  value,
  members,
  disabled,
  onSave,
}: {
  field: FieldDefinition;
  value: unknown;
  members: Member[];
  disabled?: boolean;
  onSave: (value: unknown) => void;
}) {
  // 根据字段类型渲染不同输入控件。
  // 这样管理员新增字段后，项目列表会自动出现对应类型的可编辑单元格。
  if (field.type === "textarea") {
    return (
      <Textarea
        className="cell-textarea"
        defaultValue={typeof value === "string" ? value : ""}
        disabled={disabled}
        onBlur={(event) => onSave(event.target.value)}
      />
    );
  }

  if (field.type === "number") {
    return (
      <Input
        className="cell-input"
        type="number"
        defaultValue={typeof value === "number" ? value : ""}
        disabled={disabled}
        onBlur={(event) => onSave(event.target.value)}
      />
    );
  }

  if (field.type === "boolean") {
    return (
      <label className="cell-checkbox">
        <Checkbox checked={Boolean(value)} disabled={disabled} onCheckedChange={(checked) => onSave(checked === true)} />
        <span>{value ? "是" : "否"}</span>
      </label>
    );
  }

  if (field.type === "date") {
    return <DateCellInput value={typeof value === "string" ? value : ""} disabled={disabled} onSave={onSave} />;
  }

  if (field.type === "select") {
    return (
      <SelectBox
        className="cell-input"
        value={typeof value === "string" && value ? value : "__empty__"}
        disabled={disabled}
        onChange={(nextValue) => onSave(nextValue === "__empty__" ? "" : nextValue)}
        options={[
          { value: "__empty__", label: "未选择" },
          ...(field.options ?? []).map((option) => ({ value: option, label: option })),
        ]}
      />
    );
  }

  if (field.type === "multi_select") {
    const selectedValues = Array.isArray(value) ? value.map(String) : [];
    return (
      <MultiSelectBox
        className="cell-input"
        values={selectedValues}
        options={field.options ?? []}
        disabled={disabled}
        onChange={onSave}
      />
    );
  }

  if (field.type === "member") {
    return (
      <SelectBox
        className="cell-input"
        value={typeof value === "number" ? String(value) : "__empty__"}
        disabled={disabled}
        onChange={(nextValue) => onSave(nextValue === "__empty__" ? "" : nextValue)}
        options={[
          { value: "__empty__", label: "未选择" },
          ...members.map((member) => ({ value: String(member.id), label: member.real_name })),
        ]}
      />
    );
  }

  return (
    <Input
      className="cell-input"
      defaultValue={typeof value === "string" ? value : ""}
      disabled={disabled}
      onBlur={(event) => onSave(event.target.value)}
    />
  );
}

function DateCellInput({ value, disabled, onSave }: { value: string; disabled?: boolean; onSave: (value: unknown) => void }) {
  // 自定义日期面板替代浏览器原生 date picker，保证日历也遵守 shadcn 主题。
  const parsedDate = parseIsoDate(value);
  const today = new Date();
  const [open, setOpen] = useState(false);
  const [viewDate, setViewDate] = useState(() => parsedDate ?? today);
  const monthStart = new Date(viewDate.getFullYear(), viewDate.getMonth(), 1);
  const dayCells = buildCalendarCells(viewDate);

  function saveDate(nextDate: Date) {
    onSave(toIsoDate(nextDate));
    setViewDate(nextDate);
    setOpen(false);
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          className="date-cell-trigger"
          type="button"
          variant="outline"
          disabled={disabled}
        >
          <span>{value || "年 /月/日"}</span>
        </Button>
      </PopoverTrigger>
      <PopoverContent className="date-picker-panel">
          <div className="date-picker-header">
            <strong>{monthStart.getFullYear()}年{String(monthStart.getMonth() + 1).padStart(2, "0")}月</strong>
            <div className="date-picker-nav">
              <Button size="icon-xs" variant="ghost" type="button" onClick={() => setViewDate(new Date(viewDate.getFullYear(), viewDate.getMonth() - 1, 1))}>‹</Button>
              <Button size="icon-xs" variant="ghost" type="button" onClick={() => setViewDate(new Date(viewDate.getFullYear(), viewDate.getMonth() + 1, 1))}>›</Button>
            </div>
          </div>
          <div className="date-picker-grid date-picker-weekdays">
            {["一", "二", "三", "四", "五", "六", "日"].map((weekday) => <span key={weekday}>{weekday}</span>)}
          </div>
          <div className="date-picker-grid">
            {dayCells.map((date) => {
              const isoDate = toIsoDate(date);
              const isCurrentMonth = date.getMonth() === viewDate.getMonth();
              const isSelected = isoDate === value;
              return (
                <Button
                  className={isCurrentMonth ? "date-picker-day" : "date-picker-day muted"}
                  data-selected={isSelected ? "true" : undefined}
                  key={isoDate}
                  size="icon-xs"
                  variant={isSelected ? "default" : "ghost"}
                  type="button"
                  onClick={() => saveDate(date)}
                >
                  {date.getDate()}
                </Button>
              );
            })}
          </div>
          <div className="date-picker-footer">
            <Button size="sm" variant="ghost" type="button" onClick={() => { onSave(""); setOpen(false); }}>清除</Button>
            <Button size="sm" variant="ghost" type="button" onClick={() => saveDate(today)}>今天</Button>
          </div>
      </PopoverContent>
    </Popover>
  );
}

const fieldTypeOptions: Array<{ value: FieldType; label: string }> = [
  { value: "text", label: "文本" },
  { value: "number", label: "数字" },
  { value: "select", label: "下拉菜单" },
  { value: "date", label: "日期" },
];

const projectStatusOptions = [
  { value: "pending", label: "待开始" },
  { value: "active", label: "进行中" },
  { value: "completed", label: "已完成" },
  { value: "canceled", label: "已取消" },
];

function stringRule(linkedRule: Record<string, unknown>, key: string, fallback = ""): string {
  // linked_rule 是 JSON，里面可能保存字符串、数字、布尔值。
  // 表单控件需要字符串，所以这里统一转成字符串。
  const value = linkedRule[key];
  if (value === undefined || value === null) {
    return fallback;
  }
  return String(value);
}

function parseOptions(value: string): string[] | null {
  // 下拉菜单/多选的候选项支持两种写法：
  // 1. 每行一个选项，接近多维表格编辑体验；
  // 2. 用逗号分隔，方便快速输入。
  const options = value.split(/[\n,]/).map((item) => item.trim()).filter(Boolean);
  return options.length ? options : null;
}

function isRequest404(error: unknown): boolean {
  // axios 错误对象里会带 response.status。
  // 这里不用引入 axios 类型，避免把 UI 组件和请求库强绑定。
  return typeof error === "object" && error !== null && "response" in error
    && (error as { response?: { status?: number } }).response?.status === 404;
}

function parseIsoDate(value: string): Date | null {
  // 日期字段统一保存为 YYYY-MM-DD，方便后端和表格展示直接复用。
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) {
    return null;
  }
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return Number.isNaN(date.getTime()) ? null : date;
}

function toIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function buildCalendarCells(viewDate: Date): Date[] {
  // 生成 6 行 x 7 列日期，保证弹层高度稳定，不会因为月份不同跳动。
  const monthStart = new Date(viewDate.getFullYear(), viewDate.getMonth(), 1);
  const mondayIndex = (monthStart.getDay() + 6) % 7;
  const firstCell = new Date(monthStart);
  firstCell.setDate(monthStart.getDate() - mondayIndex);
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(firstCell);
    date.setDate(firstCell.getDate() + index);
    return date;
  });
}

function normalizeCustomInput(field: FieldDefinition, value: unknown): unknown {
  // 前端控件拿到的值大多是字符串。
  // 提交前按字段类型转成后端校验需要的形状。
  if (field.type === "number") {
    if (value === "" || value === null || value === undefined) {
      return null;
    }
    return Number(value);
  }
  if (field.type === "boolean") {
    return Boolean(value);
  }
  if (field.type === "member") {
    return value === "" || value === null || value === undefined ? null : Number(value);
  }
  if (field.type === "multi_select") {
    return Array.isArray(value) ? value : [];
  }
  return value;
}

function formatCustomValue(value: unknown): string {
  // 项目列表里把 JSON 值转成可读文字。
  if (value === undefined || value === null || value === "") {
    return "-";
  }
  if (Array.isArray(value)) {
    return value.join(", ");
  }
  if (typeof value === "boolean") {
    return value ? "是" : "否";
  }
  return String(value);
}

function nextRequirementStatus(current: string): string {
  // 前端只负责给出“下一步按钮”的建议。
  // 真正能不能流转，最终以后端状态机为准。
  const flow = ["unassigned", "scheduled", "in_progress", "submitted", "completed"];
  const index = flow.indexOf(current);
  return flow[Math.min(index + 1, flow.length - 1)] ?? "scheduled";
}

function nextTaskStatus(current: string): string {
  // 任务的简化推进流程。
  const flow = ["todo", "in_progress", "done"];
  const index = flow.indexOf(current);
  return flow[Math.min(index + 1, flow.length - 1)] ?? "in_progress";
}

function displayValue(value: string): string {
  // 把后端保存的枚举编码转成用户更容易看懂的中文。
  // 注意：这里仅用于显示，提交接口时仍然使用原始英文编码。
  const map: Record<string, string> = {
    pending: "待开始",
    active: "进行中",
    completed: "已完成",
    canceled: "已取消",
    unassigned: "未分配",
    scheduled: "已排期",
    in_progress: "进行中",
    submitted: "已提交",
    paused: "已暂停",
    todo: "待处理",
    done: "已完成",
    enabled: "启用",
    disabled: "停用",
    super_admin: "超级管理员",
    admin: "管理员",
    user: "普通用户",
    create: "新增",
    update: "修改",
    delete: "删除",
    restore: "恢复",
    undo: "撤销",
    change_status: "状态流转",
  };
  return map[value] ?? value;
}
