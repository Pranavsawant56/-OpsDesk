// @vitest-environment jsdom
import {test,expect} from 'vitest'
import {render,screen,fireEvent} from '@testing-library/react'
import {Form,Chip,Table} from '../src/ui'
test('status has visible text and empty queue is explicit',()=>{
 render(<><Chip value="in_progress"/><Table items={[]}/></>)
 expect(screen.getByText('In progress')).toBeTruthy()
 expect(screen.getByText('No tickets yet.')).toBeTruthy()
})
test('shows failed mutations',async()=>{
 render(<Form submit={async()=>{throw Error('Conflict')}}><button>Save</button></Form>)
 fireEvent.click(screen.getByText('Save'))
 expect((await screen.findByRole('alert')).textContent).toBe('Conflict')
})
