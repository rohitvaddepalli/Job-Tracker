import { DndContext, PointerSensor, useDroppable, useSensor, useSensors } from "@dnd-kit/core";
import type { DragEndEvent } from "@dnd-kit/core";
import type { ApplicationStatus, JobApplication } from "../types";
import { JobCard } from "./JobCard";
import { STATUS_CONFIG } from "./StatusBadge";

const KANBAN_COLUMNS: ApplicationStatus[] = [
  "applied",
  "assessment",
  "interview",
  "offer",
  "rejected",
];

interface KanbanBoardProps {
  applications: JobApplication[];
  onSelectJob: (id: string) => void;
  onStatusChange: (id: string, newStatus: ApplicationStatus) => void;
}

function KanbanColumn({
  status,
  jobs,
  onSelectJob,
}: {
  status: ApplicationStatus;
  jobs: JobApplication[];
  onSelectJob: (id: string) => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: status });
  const cfg = STATUS_CONFIG[status];

  return (
    <div
      ref={setNodeRef}
      data-testid={`kanban-col-${status}`}
      className={`w-[290px] shrink-0 flex flex-col rounded-xl border p-3 transition ${
        isOver
          ? "bg-blue-50/70 dark:bg-blue-950/40 border-blue-300 dark:border-blue-700"
          : "bg-slate-100/70 dark:bg-slate-900/60 border-slate-200 dark:border-slate-800"
      }`}
    >
      <div className="flex items-center justify-between mb-3 px-1">
        <div className="flex items-center gap-2">
          <span className={`w-2.5 h-2.5 rounded-full ${cfg.dot}`} />
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-300">
            {cfg.label}
          </h3>
        </div>
        <span className="px-2 py-0.5 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
          {jobs.length}
        </span>
      </div>

      <div className="flex flex-col gap-2.5 min-h-[160px]">
        {jobs.map((job) => (
          <JobCard key={job.id} job={job} onSelect={onSelectJob} />
        ))}
        {jobs.length === 0 && (
          <div className="flex-1 flex items-center justify-center rounded-lg border border-dashed border-slate-200 dark:border-slate-700 py-8 text-xs text-slate-400">
            Drop card here
          </div>
        )}
      </div>
    </div>
  );
}

export function KanbanBoard({
  applications,
  onSelectJob,
  onStatusChange,
}: KanbanBoardProps) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } })
  );

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over) return;
    const jobId = String(active.id);
    const targetStatus = String(over.id) as ApplicationStatus;
    const currentStatus = active.data.current?.status as ApplicationStatus | undefined;

    if (KANBAN_COLUMNS.includes(targetStatus) && currentStatus !== targetStatus) {
      onStatusChange(jobId, targetStatus);
    }
  };

  return (
    <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
      <div className="flex gap-4 overflow-x-auto pb-4 kanban-scroll">
        {KANBAN_COLUMNS.map((status) => (
          <KanbanColumn
            key={status}
            status={status}
            jobs={applications.filter((app) => app.status === status)}
            onSelectJob={onSelectJob}
          />
        ))}
      </div>
    </DndContext>
  );
}
