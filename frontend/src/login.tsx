import {api, type User} from './api'
import {Form, Input} from './ui'

export const brand = <div className="brand"><span>◈</span> OpsDesk</div>

export function Login({onSuccess}: {onSuccess: (account: User) => void}) {
  return (
    <main className="login">
      <section>
        {brand}
        <h1>IT Support Portal</h1>
        <Form submit={async fields => {
          const response = await api<User>('/auth/login', 'POST', Object.fromEntries(fields))
          onSuccess(response.data)
        }}>
          <Input name="email" type="email" max={191}/>
          <Input name="password" type="password" max={256}/>
          <button>Sign in</button>
        </Form>
      </section>
    </main>
  )
}
