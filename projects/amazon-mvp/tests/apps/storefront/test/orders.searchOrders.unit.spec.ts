// @vitest-environment jsdom
import { createElement } from 'react';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { OrderResponse } from '@amazon-mvp/api-contract';
import { CartProvider } from '../src/features/cart/cart-provider';
import { OrdersView } from '../src/features/orders/orders-view';
import {
  deliveryStatus,
  orderCountLabel,
  ordersInPeriod,
  periodOptions,
  returnWindow,
  searchOrders,
} from '../src/features/orders/order-presentation';

vi.mock('next/navigation', () => ({ usePathname: () => '/orders' }));

afterEach(cleanup);

const order = (
  id: string,
  placedAt: string,
  name: string,
  extra: Partial<OrderResponse> = {},
): OrderResponse => ({
  id,
  orderNumber: `702-000000${id.slice(-1)}-1234567`,
  status: 'PENDING',
  subtotalMinor: 32900,
  shippingMinor: 0,
  discountMinor: 0,
  totalMinor: 32900,
  currency: 'BRL',
  shippingAddress: null,
  paymentMethod: 'SIMULATED_CARD',
  paymentCard: null,
  installments: null,
  placedAt,
  deliveredAt: null,
  deliveryNote: null,
  lines: [
    {
      productId: `product-${id}`,
      productName: name,
      sku: 'DEMO-p6',
      quantity: 1,
      unitPriceMinor: 32900,
      lineTotalMinor: 32900,
      currency: 'BRL',
    },
  ],
  ...extra,
});

const NOW = new Date('2026-09-29T12:00:00Z');
beforeEach(() => { vi.useFakeTimers({ toFake: ['Date'] }); vi.setSystemTime(NOW); });
afterEach(() => vi.useRealTimers());
const ORDERS = [
  order('o1', '2026-08-10T13:32:00Z', 'Controle Sem Fio para Console, Preto', {
    status: 'FULFILLED',
    deliveredAt: '2026-08-17T15:10:00Z',
    deliveryNote: 'O pacote foi entregue nas mãos de um morador.',
  }),
  order('o2', '2025-05-15T12:00:00Z', 'Kindle 11ª Geração'),
  order('o3', '2024-11-20T12:00:00Z', 'Air Fryer Elétrica'),
];

it('searches product names (accent/case-insensitive) and order numbers', () => {
  expect(searchOrders(ORDERS, 'CONTROLE').map((o) => o.id)).toEqual(['o1']);
  expect(searchOrders(ORDERS, 'eletrica').map((o) => o.id)).toEqual(['o3']);
  expect(searchOrders(ORDERS, '702-0000002-1234567').map((o) => o.id)).toEqual(['o2']);
  expect(searchOrders(ORDERS, '70200000031234567').map((o) => o.id)).toEqual(['o3']);
  expect(searchOrders(ORDERS, 'xyz')).toEqual([]);
  expect(searchOrders(ORDERS, '  ')).toHaveLength(3);
});
