import { ReactNode } from 'react';

interface PageHeaderProps {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}

export function PageHeader({ eyebrow, title, description, action }: PageHeaderProps) {
  return (
    <section className="bg-[#1b2a4a] text-white">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-end justify-between gap-4 px-6 pb-6 pt-7 lg:px-16">
        <div className="space-y-1.5">
          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-[#d9a441]">
            {eyebrow}
          </p>
          <h1 className="font-serif-legal text-[28px] font-bold leading-[35px] text-white sm:text-[31px] sm:leading-[37px]">
            {title}
          </h1>
          <p className="max-w-3xl text-[13px] leading-5 text-[#d5dae5]">{description}</p>
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
    </section>
  );
}
