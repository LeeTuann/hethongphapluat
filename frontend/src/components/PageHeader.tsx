import { ReactNode } from 'react';

interface PageHeaderProps {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}

export function PageHeader({ eyebrow, title, description, action }: PageHeaderProps) {
  return (
    <section className="bg-hero text-white">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-end justify-between gap-4 px-3.5 pb-5 pt-6 sm:px-6 sm:pb-6 sm:pt-7 lg:px-10 xl:px-12">
        <div className="min-w-0 space-y-1.5">
          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-gold">
            {eyebrow}
          </p>
          <h1 className="font-serif-legal text-2xl font-bold leading-tight text-white sm:text-[31px] sm:leading-[37px]">
            {title}
          </h1>
          <p className="max-w-3xl text-[13px] leading-5 text-[#d5dae5]">{description}</p>
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
    </section>
  );
}
