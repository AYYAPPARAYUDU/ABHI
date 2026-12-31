import { Component, effect, ChangeDetectorRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { GlassCardComponent } from '../shared/components/glass-card/glass-card.component';
import { StatusPillComponent } from '../shared/components/status-pill/status-pill.component';
import { EarningsService } from '../services/earnings.service';

@Component({
  selector: 'ag-payouts',
  standalone: true,
  imports: [CommonModule, FormsModule, GlassCardComponent, StatusPillComponent],
  templateUrl: './payouts.component.html',
  styleUrl: './payouts.component.scss'
})
export class PayoutsComponent {
  availableBalance = 0;
  withdrawalAmount: number | null = null;
  payoutMethod = 'bank_transfer';
  
  rules = [
    { text: 'Minimum withdrawal amount is $100 USD.', icon: 'fa-info-circle', color: '#06b6d4' },
    { text: 'Maximum withdrawal per transaction is $10,000 USD.', icon: 'fa-shield-alt', color: '#10b981' },
    { text: 'Payouts are processed within 3-5 business days.', icon: 'fa-clock', color: '#f59e0b' },
    { text: 'Ensure your banking details in Settings are up-to-date.', icon: 'fa-university', color: '#ec4899' }
  ];

  isSubmitting = false;
  successMessage = '';
  errorMessage = '';

  constructor(public earningsService: EarningsService, private cdr: ChangeDetectorRef) {
    effect(() => {
      // Simulate real balance by taking total revenue minus total paid out
      const totalRev = this.earningsService.overview().totalRevenue;
      const totalPaid = this.earningsService.getTotalPaidOut();
      this.availableBalance = Math.max(0, totalRev - totalPaid);
      this.cdr.markForCheck();
    });
  }

  submitPayout() {
    this.errorMessage = '';
    this.successMessage = '';

    if (!this.withdrawalAmount || this.withdrawalAmount <= 0) {
      this.errorMessage = 'Please enter a valid amount.';
      return;
    }

    if (this.withdrawalAmount < 100) {
      this.errorMessage = 'Minimum withdrawal amount is $100.';
      return;
    }

    if (this.withdrawalAmount > 10000) {
      this.errorMessage = 'Maximum withdrawal per request is $10,000.';
      return;
    }

    if (this.withdrawalAmount > this.availableBalance) {
      this.errorMessage = 'Insufficient available balance.';
      return;
    }

    this.isSubmitting = true;
    
    // Simulate API Call
    setTimeout(() => {
      this.isSubmitting = false;
      this.successMessage = `Successfully requested withdrawal of $${this.withdrawalAmount!.toFixed(2)}.`;
      
      // Add to mock history in service
      const newPayout = {
        id: 'PAY-' + Math.floor(Math.random() * 1000000),
        _id: 'PAY-' + Math.floor(Math.random() * 1000000),
        date: new Date().toISOString().split('T')[0],
        amount: this.withdrawalAmount!,
        amountINR: this.withdrawalAmount! * 83.5,
        status: 'pending' as const,
        method: this.payoutMethod === 'bank_transfer' ? 'Bank Transfer' : 'PayPal',
        reference: 'Processing'
      };
      
      this.earningsService.payouts.update(p => [newPayout, ...p]);
      this.withdrawalAmount = null;
    }, 1500);
  }
}
