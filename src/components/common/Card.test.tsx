import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Card } from './Card';

describe('Card Component', () => {
  it('renders title, subtitle, and body children', () => {
    render(
      <Card title="Test Title" subtitle="Test Subtitle">
        <div>Card Content Body</div>
      </Card>
    );

    expect(screen.getByText('Test Title')).toBeInTheDocument();
    expect(screen.getByText('Test Subtitle')).toBeInTheDocument();
    expect(screen.getByText('Card Content Body')).toBeInTheDocument();
  });

  it('renders footer when provided', () => {
    render(
      <Card footer="Footer note">
        <span>Content</span>
      </Card>
    );

    expect(screen.getByText('Footer note')).toBeInTheDocument();
  });
});
