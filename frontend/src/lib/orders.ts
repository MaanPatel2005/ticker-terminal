import type { OrderSide, OrderType, TimeInForce } from '../api/trading'

const PAYS = new Set<OrderSide>(['buy', 'cover'])
const VERB: Record<OrderSide, string> = { buy: 'buy', sell: 'sell', short: 'short', cover: 'cover' }

/** In plain words, when the order will fill. */
export function describeOrder(
  side: OrderSide,
  type: OrderType,
  price: string,
  tif: TimeInForce,
): string {
  const until = tif === 'day' ? 'until today’s close' : 'until you cancel it'
  const amount = price ? '$' + price : 'your price'
  if (type === 'market') return 'Fills right away at the market price'
  if (type === 'limit') {
    const better = PAYS.has(side) ? 'or lower' : 'or higher'
    return 'Fills only at ' + amount + ' ' + better + '. Active ' + until
  }
  const direction = PAYS.has(side) ? 'rises to' : 'falls to'
  return (
    'When the price ' +
    direction +
    ' ' +
    amount +
    ', a market order to ' +
    VERB[side] +
    ' is placed. Active ' +
    until
  )
}
